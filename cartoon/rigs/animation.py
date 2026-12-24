"""Continuous 2D mesh deformation of the project's original raster characters.
Not a multilayer skeletal rig. Original assets remain unchanged.
"""
from cartoon.paths import PROJECT_ROOT
import math
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
from cartoon.story.pacing import active_voice, is_speaking

ASSETS=PROJECT_ROOT/"assets"
HUMANS={"farmer","woman","elder","farmer_gesture","farmer_walk"}
# Coordinates are original source-image pixels, normalized when rendering.
# Face positions have been measured on the original transparent sprite art.
FACES={
 "farmer":(115,76,9,3,(72,28,19)), "farmer_gesture":(118,78,11,3,(78,32,19)),
 "farmer_walk":(164,77,9,3,(72,28,19)),
 "woman":(96,70,9,3,(120,39,39)), "elder":(121,85,9,2,(76,40,24)),
}
# Different mesh zones are driven continuously with separate cadence.
# Gaussian weights taper at joint boundaries; offsets are inverse-sampled.
def bump(x,y,cx,cy,sx,sy):
    return math.exp(-.5*(((x-cx)/sx)**2+((y-cy)/sy)**2))

def smooth(x):
    x=max(0,min(1,x));return x*x*(3-2*x)

def actor_motion(actor,t,duration,scene):
    start=actor.get("start",0);elapsed=max(0,t-start)
    action=actor.get("action","idle") if t>=start else "idle"
    move=max(.15,actor.get("move_seconds",duration-start))
    p=max(0,min(1,elapsed/move))
    active=action in ("walk","run","fly","float") and p<1
    follow=smooth(p)
    x=actor["x"]+(actor.get("end_x",actor["x"])-actor["x"])*follow
    if action in ("walk","run","fly","float") and not active:action="idle"
    ident=actor.get("id",actor["asset"])
    mouth=active_voice(scene,ident,t)
    # Dialogue drives mouth and restrained gesture, never narrator speech.
    if is_speaking(scene,ident,t) and action=="idle" and actor["asset"] in HUMANS:action="talk"
    # Ease locomotion on and off; no constant sliding after target reached.
    weight=smooth(min(p*8,(1-p)*8)) if active else 0
    return x,action,elapsed,weight,mouth

def face_image(base,name,mouth,blink):
    img=base.copy()
    if name in FACES and mouth>0:
        x,y,w,h,c=FACES[name]
        # Small, amplitude-dependent mouth opening painted in the existing outline.
        hh=max(1,round(h*(.45+1.65*mouth)))
        draw=ImageDraw.Draw(img)
        draw.ellipse((x-w/2,y-hh/2,x+w/2,y+hh/2),fill=c)
        if hh>=4:
            draw.ellipse((x-w*.28,y+hh*.02,x+w*.28,y+hh*.42),fill=(190,72,68,255))
    return img

@lru_cache(maxsize=20)
def source(name):
    return Image.open(ASSETS/(name+".png")).convert("RGBA")

def inverse_point(x,y,kind,action,phase,weight,blink):
    # x/y in source sprite normalized coordinate system.
    sine=math.sin(phase); cosine=math.cos(phase)
    human=kind in HUMANS
    dx=dy=0.0
    if human:
        # Head/neck and torso have separate, gentle motion zones.
        head=bump(x,y,.66,.16,.43,.20)
        torso=bump(x,y,.53,.46,.46,.30)
        dx+=(.017*sine)*head;dy+=(.006*cosine)*head+.005*sine*torso
        if action in ("nod","talk"):
            dx+=.033*sine*head;dy+=.014*sine*head
        if action=="gesture" or action=="talk":
            # Extended arm articulates around shoulder while body stays steady.
            hand=bump(x,y,.88,.32,.30,.19)
            dy+=.047*sine*hand;dx+=.020*cosine*hand
        if action=="walk":
            # Opposite foot phase and counter-swinging arms from the neutral pose.
            bottom=smooth((y-.60)/.36)
            left=bump(x,y,.25,.87,.24,.28);right=bump(x,y,.77,.87,.25,.28)
            dx+=weight*.16*sine*bottom*(left-right)
            dy-=weight*.038*bottom*(max(0,sine)*left+max(0,-sine)*right)
            arm1=bump(x,y,.10,.48,.20,.20);arm2=bump(x,y,.94,.48,.20,.20)
            dx-=weight*.048*sine*(arm1-arm2)
        # localized vertical compression on eye band gives a short blink.
        if blink:
            eye_y=.145 if kind!="woman" else .117
            eye=bump(x,y,.70,eye_y,.24,.036)
            dy-=blink*(y-eye_y)*.64*eye
    elif kind in ("cow","calf"):
        head=bump(x,y,.80,.23,.24,.22);tail=bump(x,y,.05,.48,.16,.25)
        dx+=.017*sine*head;dy+=.023*cosine*head
        dx+=.026*sine*tail
        if action=="walk":
            for i,cx in enumerate((.14,.30,.55,.72)):
                leg=bump(x,y,cx,.85,.15,.20)*smooth((y-.55)/.36)
                wave=math.sin(phase+(i%2)*math.pi)
                dx+=weight*.105*wave*leg;dy-=weight*.045*max(0,wave)*leg
    elif kind=="pigeon":
        wing=bump(x,y,.48,.58,.42,.34)
        if action=="fly":
            dy+=.17*sine*wing;dx+=.045*cosine*wing
        else:dy+=.018*sine*wing
    return x-dx,y-dy

@lru_cache(maxsize=512)
def animated_sprite(name,height,facing,action,phase_index,weight_index,mouth_index,blink_index):
    base=source(name); origw,origh=base.size
    mouth=mouth_index/5; blink=blink_index/4
    base=face_image(base,name,mouth,blink)
    ww=max(1,round(origw*height/origh))
    base=base.resize((ww,height),Image.Resampling.LANCZOS)
    pad=max(7,round(height*.11))
    src=Image.new("RGBA",(ww+2*pad,height+2*pad));src.alpha_composite(base,(pad,pad))
    phase=phase_index/24*math.tau; weight=weight_index/6
    ow,oh=src.size
    # Piecewise smooth inverse mesh on a fixed regular output grid.
    xs=list(range(0,ow, max(8,ww//9)))+[ow];ys=list(range(0,oh,max(8,height//14)))+[oh]
    coords={}
    for y in ys:
        for x in xs:
            nx=(x-pad)/ww;ny=(y-pad)/height
            xx,yy=inverse_point(nx,ny,name,action,phase,weight,blink)
            coords[(x,y)]=(xx*ww+pad,yy*height+pad)
    mesh=[]
    for y0,y1 in zip(ys,ys[1:]):
        for x0,x1 in zip(xs,xs[1:]):
            q=coords[(x0,y0)]+coords[(x0,y1)]+coords[(x1,y1)]+coords[(x1,y0)]
            mesh.append(((x0,y0,x1,y1),q))
    out=src.transform(src.size,Image.Transform.MESH,mesh,resample=Image.Resampling.BILINEAR)
    if name=="pigeon" and action=="fly":
        # Articulated wing overlay: match the source pigeon's charcoal/slate palette.
        # Its shoulder is fixed to the body; the wing swings independently.
        size=max(24,round(height*.83))
        wing=Image.new("RGBA",(2*size,2*size));draw=ImageDraw.Draw(wing)
        q=size
        poly=[(q,q),(q-int(q*.20),q-int(q*.22)),(q-int(q*.66),q-int(q*.48)),
              (q-int(q*.96),q-int(q*.50)),(q-int(q*.82),q-int(q*.34)),
              (q-int(q*.96),q-int(q*.26)),(q-int(q*.73),q-int(q*.13)),
              (q-int(q*.85),q+int(q*.01)),(q-int(q*.52),q+int(q*.12)),(q-int(q*.16),q+int(q*.11))]
        draw.polygon(poly,fill=(117,122,143,255),outline=(35,38,52,255),width=max(1,q//32))
        for k in range(4):
            draw.line((q-int(q*(.24+k*.14)),q-int(q*(.10+k*.06)),q-int(q*(.47+k*.10)),q+int(q*(.06-k*.09))),fill=(64,67,83,255),width=max(1,q//28))
        wing=wing.rotate(16+math.sin(phase)*57,Image.Resampling.BICUBIC,center=(q,q))
        pivot=(pad+round(ww*.57),pad+round(height*.50))
        # Transparent oversized layer avoids clipping when the bird flaps.
        ext=round(height*.35); big=Image.new("RGBA",(ow+2*ext,oh+2*ext))
        big.alpha_composite(out,(ext,ext))
        big.alpha_composite(wing,(pivot[0]+ext-q,pivot[1]+ext-q))
        out=big;pad+=ext
    if facing=="left":out=ImageOps.mirror(out)
    return out,pad

def frame_actor(actor,t,duration,scene,height):
    x,action,elapsed,weight,mouth=actor_motion(actor,t,duration,scene)
    name=actor["asset"]
    if name=="farmer" and action=="gesture":name="farmer_gesture"
    # Neutral source is continuously deformed instead of flickering between poses.
    speed=1.8 if action=="walk" else 4.7 if action=="fly" else 1.1 if action in ("talk","gesture","nod") else .46
    phase=(elapsed*speed)%1
    blinking=max(0,1-abs((elapsed+0.9)%4.5-.08)/.08)
    # Quantize only the deformation cache; motion remains smooth at 30 FPS.
    idx=round(phase*24)%24
    sprite,pad=animated_sprite(name,height,actor.get("facing","right"),action,idx,round(weight*6),round(mouth*5),round(blinking*4))
    bob=-.005*weight*abs(math.sin(elapsed*math.tau*speed)) if action=="walk" else -.002*math.sin(elapsed*2.2)
    if action=="fly":bob+=.017*math.sin(elapsed*math.tau*.8)
    body_width=sprite.width-2*pad
    anchor_frac=.33 if name=="farmer_gesture" else .50
    if actor.get("facing","right")=="left":anchor_frac=1-anchor_frac
    anchor=pad+round(body_width*anchor_frac)
    return sprite,pad,x,bob,action,anchor
