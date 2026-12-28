"""Layered raster cutout rigs using the original painted sprites.
Each chain has independent parent/child bone angles, with a soft mesh around
its elbow/knee. No model or new asset download is required.
"""
import math
import numpy as np
from functools import lru_cache
from PIL import Image, ImageDraw, ImageOps
from cartoon.rigs.animation import source, smooth

TAU=math.tau
PAD=100

def add(p,q): return p[0]+q[0],p[1]+q[1]
def sub(p,q): return p[0]-q[0],p[1]-q[1]
def scale(p,k): return p[0]*k,p[1]*k
def length(p): return math.hypot(*p)
def unit(p):
    n=max(1e-6,length(p)); return scale(p,1/n)
def angle(p): return math.atan2(p[1],p[0])
def rot(p,a):
    c,s=math.cos(a),math.sin(a)
    return (c*p[0]-s*p[1],s*p[0]+c*p[1])
def lerp(a,b,t):return a+(b-a)*t

def ik(root,target,l1,l2,bend=1):
    """Analytic, clamped two-bone IK. Returns elbow/knee and wrist/ankle."""
    v=sub(target,root)
    d=max(abs(l1-l2)+.01,min(l1+l2-.01,length(v)))
    u=unit(v) if length(v)>1e-6 else (0,1)
    a=(l1*l1-l2*l2+d*d)/(2*d)
    h=math.sqrt(max(0,l1*l1-a*a))
    middle=add(add(root,scale(u,a)),scale((-u[1],u[0]),h*bend))
    return middle,add(root,scale(u,d))

# Source-space coordinates, measured on the original assets.
# Layers have deliberate overlaps underneath the tunic / shoulder.
# A polygon clips only the original artwork, not a redrawn character.
FARMER={
 "rear_leg": ([(54,249),(101,247),(103,285),(108,304),(119,318),(108,329),(81,346),(63,349),(56,368),(63,403),(60,424),(0,424),(0,351),(40,330),(47,294)],((80,249),(65,320),(29,377))),
 "front_leg": ([(101,247),(171,247),(181,290),(187,325),(200,358),(212,375),(258,369),(258,424),(182,424),(177,376),(143,352),(117,322),(103,295),(95,270)],((130,251),(151,327),(197,388))),
 "torso": ([(76,85),(157,88),(173,109),(174,145),(169,170),(168,200),(180,252),(176,263),(116,264),(105,248),(98,259),(72,263),(60,251),(72,213),(81,190),(86,155),(93,140),(102,136),(96,106),(80,98)],None),
 "head": ([(82,0),(177,0),(190,68),(164,85),(151,101),(118,108),(94,90),(75,72)],None),
}
# Mask the portrait at shoulder/neck, preserving its hair, clothes and face.
PORTRAITS={
 "woman": {
  "head": ([(10,0),(118,0),(122,85),(103,103),(73,108),(45,99),(20,101),(0,66)],None),
  "body": ([(16,94),(86,85),(126,102),(128,164),(112,198),(137,290),(144,440),(0,440),(10,295),(10,176)],None),
  "arm": ([(14,120),(49,119),(45,167),(34,211),(35,246),(49,276),(29,298),(9,297),(0,271),(5,230),(7,190)],((28,140),(16,216),(21,263))),
  "neck":(75,103),"mouth":(96,71),"eye":(84,53)
 },
 "elder": {
  "head": ([(24,0),(147,0),(147,100),(126,117),(79,115),(53,99),(22,78)],None),
  "body": ([(15,92),(74,93),(124,106),(147,138),(147,440),(0,440),(0,166)],None),
  "neck":(92,106),"mouth":(120,94),"eye":(111,54)
 }
}

@lru_cache(maxsize=32)
def layer(name,key):
    spec=FARMER if name=="farmer_walk" else PORTRAITS[name]
    poly,_=spec[key]
    im=source(name).copy()
    mask=Image.new("L",im.size)
    ImageDraw.Draw(mask).polygon(poly,fill=255)
    from PIL import ImageChops
    im.putalpha(ImageChops.multiply(im.getchannel("A"),mask))
    if name=="farmer_walk" and key.endswith("leg"):
        arr=np.array(im)
        yy=np.arange(im.height)[:,None]
        yellow=(arr[:,:,0]>150)&(arr[:,:,1]<195)&(arr[:,:,2]<80)&(yy<280)
        arr[:,:,3][yellow]=0
        im=Image.fromarray(arr,"RGBA")
    return im

def rigid(im,size,pivot,dst,rotation=0):
    c,s=math.cos(rotation),math.sin(rotation)
    # Output -> source affine, with padded canvas and an explicit pivot.
    dx,dy=add(dst,(PAD,PAD));px,py=pivot
    return im.transform(size,Image.Transform.AFFINE,(c,s,px-c*dx-s*dy,-s,c,py+s*dx-c*dy),
        Image.Resampling.BILINEAR)

def chain(im,size,bones,dst,soft=16):
    """Forward skinning of a regular triangular mesh. Mapping each triangle
    back into its original cutout avoids ghost limbs on sharply bent joints.
    """
    a,b,c=bones; A,B,C=dst
    r1=angle(sub(B,A))-angle(sub(b,a));r2=angle(sub(C,B))-angle(sub(c,b))
    axis=unit(add(unit(sub(b,a)),unit(sub(c,b))))
    if length(axis)<.1:axis=unit(sub(c,b))
    x0,y0,x1,y1=im.getbbox()
    xs=list(range(x0,x1,9))+[x1];ys=list(range(y0,y1,9))+[y1]
    grid={}
    for y in ys:
        for x in xs:
            v=sub((x,y),b);k=smooth((v[0]*axis[0]+v[1]*axis[1]+soft)/(2*soft))
            u,z=rot(v,r1),rot(v,r2)
            grid[x,y]=add(add(B,(lerp(u[0],z[0],k),lerp(u[1],z[1],k))),(PAD,PAD))
    minx=max(0,math.floor(min(p[0] for p in grid.values()))-2);maxx=min(size[0],math.ceil(max(p[0] for p in grid.values()))+2)
    miny=max(0,math.floor(min(p[1] for p in grid.values()))-2);maxy=min(size[1],math.ceil(max(p[1] for p in grid.values()))+2)
    w,h=maxx-minx,maxy-miny
    if w<=0 or h<=0:return Image.new("RGBA",size)
    mx=np.full((h,w),-1.,dtype=np.float32);my=mx.copy()
    for y,Y in zip(ys,ys[1:]):
        for x,X in zip(xs,xs[1:]):
            for src in (((x,y),(X,y),(X,Y)),((x,y),(X,Y),(x,Y))):
                p,q,r=[sub(grid[i],(minx,miny)) for i in src]
                v=sub(q,p);z=sub(r,p);det=v[0]*z[1]-v[1]*z[0]
                if abs(det)<.001:continue
                l=max(0,math.floor(min(p[0],q[0],r[0]))); rr=min(w,math.ceil(max(p[0],q[0],r[0]))+1)
                t=max(0,math.floor(min(p[1],q[1],r[1])));bb=min(h,math.ceil(max(p[1],q[1],r[1]))+1)
                if l>=rr or t>=bb:continue
                gy,gx=np.ogrid[t:bb,l:rr];xx=gx-p[0];yy=gy-p[1]
                u=(xx*z[1]-yy*z[0])/det;k=(v[0]*yy-v[1]*xx)/det
                ok=(u>=-1e-5)&(k>=-1e-5)&(u+k<=1.00001)
                s,ss,sss=src
                mx[t:bb,l:rr][ok]=(s[0]+u*(ss[0]-s[0])+k*(sss[0]-s[0]))[ok]
                my[t:bb,l:rr][ok]=(s[1]+u*(ss[1]-s[1])+k*(sss[1]-s[1]))[ok]
    # Premultiplied bilinear sampling avoids dark pixels at cutout edges.
    ar=np.asarray(im,dtype=np.float32)/255
    ar[:,:,:3]*=ar[:,:,3:4]
    valid=(mx>=0)&(my>=0)&(mx<im.width)&(my<im.height)
    x=np.clip(mx,0,im.width-1);y=np.clip(my,0,im.height-1)
    X=x.astype(int);Y=y.astype(int);xf=(x-X)[...,None];yf=(y-Y)[...,None]
    X1=np.minimum(X+1,im.width-1);Y1=np.minimum(Y+1,im.height-1)
    pixels=(ar[Y,X]*(1-xf)+ar[Y,X1]*xf)*(1-yf)+(ar[Y1,X]*(1-xf)+ar[Y1,X1]*xf)*yf
    pixels[~valid]=0
    pixels[:,:,:3]/=np.maximum(pixels[:,:,3:4],1e-6)
    out=Image.new("RGBA",size);out.alpha_composite(Image.fromarray(np.uint8(np.clip(pixels*255,0,255)),"RGBA"),(minx,miny))
    return out

def solve(bones,root,target,bend):
    a,b,c=bones; mid,end=ik(root,target,length(sub(b,a)),length(sub(c,b)),bend)
    return root,mid,end

# Painted eye centres of the legacy heads (the woman's far eye is visible too).
LEGACY_EYES={"woman":((84,53),(100,47)),"elder":((111,54),),"farmer_walk":((154,52),)}

def face(im,name,mouth,blink,expression):
    """Draw small mouth shapes and eyelids on the original portrait.
    No dialogue activity -> mouth remains closed/original.
    """
    from cartoon.rigs import face_emotions
    expression,shift=face_emotions.split(expression)
    if shift or expression in ("angry","sad","scared","surprised"):
        # V0.5.9: bend the painted brows and move the pupils; the painted
        # mouth of these portraits stays (it is half hidden by a moustache).
        im=face_emotions.emote(im,LEGACY_EYES[name],expression,shift,spacing=26,nose=1,key=("legacy",name))
    im=im.copy();d=ImageDraw.Draw(im)
    if name=="farmer_walk":x,y,ex,ey=155,75,154,52
    elif name=="woman":x,y=PORTRAITS[name]["mouth"];ex,ey=PORTRAITS[name]["eye"]
    else:x,y=PORTRAITS[name]["mouth"];ex,ey=PORTRAITS[name]["eye"]
    if mouth>.08:
        h=1+round(5*mouth);w=5 if mouth<.5 else 7
        d.ellipse((x-w,y-h,x+w,y+h),fill=(83,36,30,255))
        if mouth>.55:d.arc((x-w+2,y-h+2,x+w-2,y+h-1),8,170,fill=(219,113,102,255),width=2)
    elif expression=="happy":
        d.arc((x-6,y-4,x+6,y+3),8,165,fill=(99,45,31,255),width=2)
    if expression=="concerned":
        d.line((ex-5,ey-11,ex+5,ey-8),fill=(75,38,24,255),width=2)
    if blink>.35:
        skin=im.getpixel((ex-4,ey+8))
        if skin[3]>0:
            d.ellipse((ex-6,ey-4,ex+6,ey+4),fill=skin)
            d.arc((ex-6,ey-4,ex+6,ey+3),5,175,fill=(70,31,23,255),width=2)
    return im

def foot_target(phase,ground=390,stride=53):
    """Stance moves backward relative to hips, swing moves ahead and lifts."""
    p=phase%1
    if p<.60:
        q=p/.60
        return stride*(.5-q),ground
    q=(p-.60)/.40
    return stride*(-.5+smooth(q)),ground-27*math.sin(math.pi*q)

# The sleeve cutouts from the single walking reference have incomplete
# shoulder silhouettes. Use a clean, color-matched sleeve and the original
# painted forearm/hand. Both joints are registered in the torso's coordinate
# system, not in independently approximated screen coordinates.
FARMER_ARMS={
    "rear_arm": ((90,117),(46,177),(31,231)),
    "front_arm": ((156,121),(183,183),(229,214)),
}
FARMER_HIP=(113,252)
ARM_OUTLINE=(59,45,24,255)
ARM_GOLD=(240,179,13,255)
ARM_SKIN=(251,169,100,255)

def parent_point(point,pivot,dst,rotation):
    """Use the exact same parent transform as rigid(), before padding."""
    return add(dst,rot(sub(point,pivot),rotation))

def joint_overlap(parent,child,joint,radius=10):
    """Fraction of the joint disk where the two painted layers overlap.
    This checks actual alpha coverage, not just matching numerical pivots.
    """
    if parent.size!=child.size:raise ValueError("Joint layers must share a canvas")
    x,y=add(joint,(PAD,PAD));r=radius
    l,t=max(0,math.floor(x-r)),max(0,math.floor(y-r))
    rr,bb=min(parent.width,math.ceil(x+r+1)),min(parent.height,math.ceil(y+r+1))
    if rr<=l or bb<=t:return 0.0
    yy,xx=np.ogrid[t:bb,l:rr];disk=(xx-x)**2+(yy-y)**2<=r*r
    a=np.asarray(parent.crop((l,t,rr,bb)).getchannel("A"))
    b=np.asarray(child.crop((l,t,rr,bb)).getchannel("A"))
    return float(np.count_nonzero((a>=128)&(b>=128)&disk))/max(1,np.count_nonzero(disk))

def compose_arm_depth(body,far_arm,near_arm,foreground=()):
    """Compose depth in character space, before facing/mirroring.

    Far arm is behind the ENTIRE body (legs, pelvis, torso), not only the
    shirt. The near arm is in front. Antialiased edges use normal source-over.
    Foreground accessories/head may cover the near arm as authored.
    """
    out=Image.alpha_composite(far_arm,body)
    out.alpha_composite(near_arm)
    for layer in foreground:out.alpha_composite(layer)
    return out

def require_joint_attachment(parent,child,joint,label,radius=10,minimum=.28):
    overlap=joint_overlap(parent,child,joint,radius)
    if overlap<minimum:
        raise ValueError(f"Rig attachment failed: {label} overlap {overlap:.3f} below {minimum:.3f}")
    return overlap

def mark_connected(mask, seed):
    """Mark the seed's four-connected white component as 128 in a binary L mask."""
    x, y = seed
    width, height = mask.size
    if not (0 <= x < width and 0 <= y < height):
        return 0
    pixels = bytearray(mask.tobytes())
    pending = [y*width + x]
    count = 0
    while pending:
        seed = pending.pop()
        if pixels[seed] != 255:
            continue
        row = seed - seed % width
        left = pixels.rfind(0, row, seed)
        left = row if left < 0 else left+1
        right = pixels.find(0, seed, row+width)
        if right < 0:
            right = row+width
        count += right-left
        pixels[left:right] = b"\x80" * (right-left)
        # Only overlapping runs above and below connect. Never wrap a row.
        for offset in (-width, width):
            start, stop = left+offset, right+offset
            if start < 0 or stop > len(pixels):
                continue
            while (next_seed := pixels.find(255, start, stop)) >= 0:
                pending.append(next_seed)
                start = pixels.find(0, next_seed, stop)
                if start < 0:
                    break
    mask.frombytes(bytes(pixels))
    return count


def alpha_connected_fraction(im,root,threshold=128):
    """Return the fraction of opaque pixels connected to a joint seed."""
    p=tuple(round(v) for v in add(root,(PAD,PAD)))
    mask=im.getchannel("A").point(lambda v:255 if v>=threshold else 0)
    total=mask.histogram()[255]
    return mark_connected(mask, p)/total if total else 0.

@lru_cache(maxsize=2)
def farmer_forearm(key):
    """Keep the original hand shape, skin shading and finger outlines."""
    im=source("farmer_walk").copy()
    poly={
        "rear_arm":[(25,170),(63,174),(65,185),(55,202),(48,222),(52,247),(47,259),(38,269),(8,269),(3,247),(13,216),(20,188)],
        "front_arm":[(173,177),(195,174),(208,188),(222,196),(250,198),(258,213),(254,234),(226,239),(213,217),(193,207),(173,197)],
    }[key]
    from PIL import ImageChops,ImageFilter
    mask=Image.new("L",im.size);ImageDraw.Draw(mask).polygon(poly,fill=255)
    ar=np.asarray(im,dtype=np.int16);r,g,b=ar[:,:,0],ar[:,:,1],ar[:,:,2]
    skin=(r>80)&(r>g+25)&(g>b+20)&(b>39)&(ar[:,:,3]>0)
    # Include two pixels of the original black linework, but not unrelated
    # sleeve or tunic fabric inside the hand cutout polygon.
    color=Image.fromarray(np.uint8(skin)*255,"L").filter(ImageFilter.MaxFilter(5))
    mask=ImageChops.multiply(mask,color)
    im.putalpha(ImageChops.multiply(im.getchannel("A"),mask))
    return im

@lru_cache(maxsize=2)
def farmer_sleeve(key):
    """An antialiased local upper-arm sleeve with a closed rounded root.
    Draw only the previously missing joint garment; the palette comes from
    the original farmer illustration. Local +Y points to the elbow.
    """
    a,b,_=FARMER_ARMS[key];L=length(sub(b,a))
    # Near upper arm is slightly wider than the occluded far arm.
    wide=17 if key=="rear_arm" else 15
    pivot=(29,23);x,y=pivot;S=3
    size=(58,round(L+42));im=Image.new("RGBA",(size[0]*S,size[1]*S))
    d=ImageDraw.Draw(im); outline=ARM_OUTLINE
    def poly(points,fill,stroke=outline,width=1.8):
        points=[(round((x+i)*S),round((y+j)*S)) for i,j in points]
        d.polygon(points,fill=fill)
        if stroke:d.line(points+[points[0]],fill=stroke,width=max(1,round(width*S)),joint="curve")
    # Smooth closed shoulder cap: a semicircle, then a subtly tapered sleeve.
    cap=[(wide*math.cos(math.pi+i*math.pi/16),wide*.83*math.sin(math.pi+i*math.pi/16)) for i in range(17)]
    main=cap+[(wide-1,L*.32),(wide-3,L-12),(wide-3,L-4),
              (-wide+2,L-4),(-wide+1,L*.35),(-wide,0)]
    poly(main,ARM_GOLD)
    # Original-style shaded fabric and folded sleeve cuff.
    poly([(-wide+3,5),(-wide+7,12),(-wide+6,L-13),(-wide+4,L-9),(-wide+2,L-13)],
         (222,155,13,255),None)
    cuff=wide-1
    poly([(-cuff,L-16),(-cuff-1,L-12),(-cuff-1,L+2),(-cuff+2,L+6),
          (cuff-2,L+6),(cuff+1,L+3),(cuff+1,L-12),(cuff-2,L-16)],
         (244,186,20,255),outline,1.7)
    poly([(-cuff+3,L-12),(cuff-4,L-12),(cuff-3,L-9),(-cuff+3,L-9)],(255,199,38,255),None)
    return im.resize(size,Image.Resampling.LANCZOS),pivot

@lru_cache(maxsize=1)
def farmer_torso():
    # Reconstruct the small obscured shoulder/tunic area behind the old
    # sleeve. The original scarf, buttons and tunic remain on top.
    im=Image.new("RGBA",source("farmer_walk").size)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((77,101,110,164),radius=15,fill=ARM_GOLD,outline=ARM_OUTLINE,width=2)
    d.polygon([(83,145),(111,140),(111,179),(83,165)],fill=ARM_GOLD)
    im.alpha_composite(layer("farmer_walk","torso"))
    return im

@lru_cache(maxsize=1)
def shoulder_scarf():
    # Only the top of the original scarf overlays the near shoulder. This
    # avoids painting a rectangular patch/stroke on a rotating sleeve.
    im=source("farmer_walk").copy();ar=np.asarray(im,dtype=np.int16)
    r,g,b=ar[:,:,0],ar[:,:,1],ar[:,:,2]
    cream=(r>135)&(g>125)&(b>85)&(abs(r-g)<50)&(g-b<90)
    from PIL import ImageChops,ImageFilter
    mask=Image.new("L",im.size);ImageDraw.Draw(mask).polygon([(77,84),(117,85),(138,104),(143,150),(102,154),(101,119),(86,102)],fill=255)
    color=Image.fromarray(np.uint8(cream)*255,"L").filter(ImageFilter.MaxFilter(3))
    im.putalpha(ImageChops.multiply(im.getchannel("A"),ImageChops.multiply(mask,color)))
    return im

def farmer_kinematics(action,phase,amount):
    """Parent-local shoulder transform is shared by all actions."""
    walk=amount if action=="walk" else 0.
    bob=2.8*walk*math.cos(phase*TAU*2)
    lean=20*amount if action in ("bend","pet") else 3*amount if action=="gesture" else 0.
    hip=add(FARMER_HIP,(0,bob));tilt=math.radians(lean*.55)
    arms={}
    for key,bones in FARMER_ARMS.items():
        root=parent_point(bones[0],FARMER_HIP,hip,tilt)
        wave=math.sin(phase*TAU+(math.pi if key=="rear_arm" else 0))
        if key=="front_arm":
            normal=(root[0]+13+walk*48*wave,root[1]+110-walk*8*abs(wave))
            if action in ("gesture","talk","pet","bend"):
                reach=(root[0]+73+7*math.sin(phase*TAU),root[1]+27+12*math.cos(phase*TAU))
                if action in ("pet","bend"):reach=(root[0]+70,root[1]+76)
                target=(lerp(normal[0],reach[0],amount),lerp(normal[1],reach[1],amount))
            else:target=normal
            bend=1
        else:
            target=(root[0]-12+walk*49*wave,root[1]+114-walk*8*abs(wave));bend=-1
        if action=="walk" and walk>0:
            # Walk is shoulder-driven FK, not an IK reach to a moving hand.
            # Keep previous rest angles at the start/end of the gait.
            idle_target=(root[0]+(13 if key=="front_arm" else -12),root[1]+(110 if key=="front_arm" else 114))
            rest=solve(bones,root,idle_target,bend)
            q=phase+(.5 if key=="front_arm" else 0.)
            swing=math.cos(TAU*(q-.035))
            upper_goal=math.pi/2+.42*swing
            lower_goal=upper_goal-.12-.14*max(0.,-swing)
            def blend_angle(a,b):return a+math.atan2(math.sin(b-a),math.cos(b-a))*walk
            upper=blend_angle(angle(sub(rest[1],rest[0])),upper_goal)
            lower=blend_angle(angle(sub(rest[2],rest[1])),lower_goal)
            e=add(root,rot((length(sub(bones[1],bones[0])),0),upper))
            hand=add(e,rot((length(sub(bones[2],bones[1])),0),lower))
            arms[key]=(root,e,hand)
        else:arms[key]=solve(bones,root,target,bend)
    return hip,tilt,arms

def farmer_arm_layers(key,size,pose):
    """Joint-centered rigid parts: sleeve -> elbow -> original forearm.
    The elbow is the exact same destination pivot in both layers.
    """
    root,elbow,wrist=pose
    sleeve,pivot=farmer_sleeve(key)
    upper=rigid(sleeve,size,pivot,root,angle(sub(elbow,root))-math.pi/2)
    bones=FARMER_ARMS[key]
    lower=rigid(farmer_forearm(key),size,bones[1],elbow,angle(sub(wrist,elbow))-angle(sub(bones[2],bones[1])))
    # A skin-colored joint socket covers the small portion originally
    # concealed under the painted cuff, then the original forearm sits above.
    elbow_layer=Image.new("RGBA",size);ex,ey=add(elbow,(PAD,PAD))
    ImageDraw.Draw(elbow_layer).ellipse((ex-10,ey-10,ex+10,ey+10),fill=ARM_SKIN)
    # Check the *painted forearm* reaches this socket, not merely the two
    # artificial joint layers: a bad source mask must also stop a render.
    require_joint_attachment(elbow_layer,lower,elbow,f"{key} painted forearm",10,.12)
    elbow_layer.alpha_composite(lower)
    return upper,elbow_layer

def farmer_depth_layers(action,phase,amount,mouth,blink,expression):
    name="farmer_walk";w,h=source(name).size;size=(w+PAD*2,h+PAD*2)
    pic=Image.new("RGBA",size)
    walk=amount if action=="walk" else 0
    hip,torso_angle,arms=farmer_kinematics(action,phase,amount)
    bob=hip[1]-FARMER_HIP[1];pelvis=(0,bob)
    for idx,key in enumerate(("rear_leg","front_leg")):
        poly,bones=FARMER[key];root=add(bones[0],pelvis)
        q=phase+idx*.5
        dx,fy=foot_target(q,ground=389,stride=92)
        rest=(root[0]+(-12 if idx==0 else 13),395)
        target=(lerp(rest[0],root[0]+dx,walk),lerp(rest[1],fy,walk))
        dst=solve(bones,root,target,-1 if idx==0 else 1)
        pic.alpha_composite(chain(layer(name,key),size,bones,dst,soft=23))
    torso=rigid(farmer_torso(),size,FARMER_HIP,hip,torso_angle)
    rendered={}
    for key,pose in arms.items():
        root,elbow,wrist=pose
        upper,lower=farmer_arm_layers(key,size,pose)
        # Fail fast on any transparent gap at either connection, even in a
        # new pose that was not explicitly authored in the preview story.
        require_joint_attachment(torso,upper,root,f"{key} shoulder/{action}",11,.36)
        require_joint_attachment(upper,lower,elbow,f"{key} elbow/{action}",9,.32)
        arm=lower.copy();arm.alpha_composite(upper);rendered[key]=arm
    # These historical key names are gait roles, not camera depth.
    # In the source drawing front_arm is the camera-far arm and rear_arm
    # is near. Merge all body pieces before compositing either arm.
    pic.alpha_composite(torso)
    scarf=rigid(shoulder_scarf(),size,FARMER_HIP,hip,torso_angle)
    neck=(130,89);neckdst=parent_point(neck,FARMER_HIP,hip,torso_angle)
    nod=math.radians((4 if action in ("talk","nod","gesture") else 1.4)*math.sin(phase*TAU))
    head=rigid(face(layer(name,"head"),name,mouth,blink,expression),size,neck,neckdst,nod+torso_angle*.65)
    return pic,rendered["front_arm"],rendered["rear_arm"],(scarf,head)

def farmer_pose(action,phase,amount,mouth,blink,expression):
    body,far,near,foreground=farmer_depth_layers(action,phase,amount,mouth,blink,expression)
    return compose_arm_depth(body,far,near,foreground),(PAD+113,PAD+421)

def portrait_pose(name,action,phase,amount,mouth,blink,expression):
    w,h=source(name).size;size=(w+PAD*2,h+PAD*2)
    pic=Image.new("RGBA",size);spec=PORTRAITS[name]
    body=source(name).copy()
    mask=Image.new("L",body.size,255)
    # Keep a small overlap at the neck to hide the rotating cutout seam.
    poly=[(x,min(y,96 if name=="woman" else 100)) for x,y in spec["head"][0]]
    ImageDraw.Draw(mask).polygon(poly,fill=0)
    from PIL import ImageChops
    body.putalpha(ImageChops.multiply(body.getchannel("A"),mask))
    # The woman's visible far forearm is a separate cutout. A mild elbow
    # sweep emphasizes speech without disturbing the sari or her silhouette.
    forearm=None
    if name=="woman" and action in ("talk","gesture") and amount>0:
        forearm=source(name).copy();arm_mask=Image.new("L",forearm.size)
        ImageDraw.Draw(arm_mask).polygon([(111,205),(132,200),(143,239),(144,288),(129,297),(118,296),(119,270),(120,249),(118,237),(116,220)],fill=255)
        # Isolate peach skin + gold bangles, not the purple sari touching
        # the original arm. Expand 1px for the dark painted arm outline.
        from PIL import ImageFilter
        ar=np.asarray(forearm,dtype=np.int16);r,g,b=ar[:,:,0],ar[:,:,1],ar[:,:,2]
        skin=(r>70)&(r>g+10)&(g>b+8)&(ar[:,:,3]>0)
        color=Image.fromarray(np.uint8(skin)*255,"L").filter(ImageFilter.MaxFilter(5))
        arm_mask=ImageChops.multiply(arm_mask,color)
        forearm.putalpha(ImageChops.multiply(forearm.getchannel("A"),arm_mask))
        body.putalpha(ImageChops.multiply(body.getchannel("A"),ImageChops.invert(arm_mask)))
    pic.alpha_composite(rigid(body,size,(0,0),(0,0)))
    if forearm is not None:
        turn=math.radians(-(26+13*math.sin(phase*TAU))*amount)
        pic.alpha_composite(rigid(forearm,size,(121,211),(121,211),turn))
    n=spec["neck"]
    nod=(6 if action in ("nod","talk") else 1.5)*math.sin(phase*TAU)
    pic.alpha_composite(rigid(face(layer(name,"head"),name,mouth,blink,expression),size,n,n,math.radians(nod)))
    return pic,(PAD+w*.5,PAD+h-1)

@lru_cache(maxsize=512)
def rig_sprite(name,height,facing,action,phase_i,amount_i,mouth_i,blink_i,expression="neutral"):
    phase=phase_i/36;amount=amount_i/12;mouth=mouth_i/6;blink=blink_i/4
    if name=="farmer":im,anchor=farmer_pose(action,phase,amount,mouth,blink,expression)
    else:im,anchor=portrait_pose(name,action,phase,amount,mouth,blink,expression)
    # Tight fixed canvas around body, ample space for arm gestures. Use a
    # constant registration point so varying limb extents never shift actors.
    crop=(max(0,round(anchor[0]-155)),max(0,round(anchor[1]-475)),
          min(im.width,round(anchor[0]+190)),min(im.height,round(anchor[1]+35)))
    im=im.crop(crop);ax=anchor[0]-crop[0];ay=anchor[1]-crop[1]
    factor=height/(424 if name=="farmer" else 440)
    size=(max(1,round(im.width*factor)),max(1,round(im.height*factor)))
    im=im.resize(size,Image.Resampling.LANCZOS);ax=round(ax*factor);ay=round(ay*factor)
    if facing=="left":im=ImageOps.mirror(im);ax=im.width-ax
    return im,ax,ay

# Quadruped bones measured on the source PNGs. Each leg has its own phase
# (opposite diagonal pairs), plus independent neck and tail.
ANIMALS={
 "calf":{
 "body": [(48,57),(216,50),(247,90),(249,150),(225,176),(202,169),(190,202),(168,195),(154,163),(109,164),(88,184),(72,178),(58,175),(45,147),(43,99)],
 "head": [(177,0),(331,0),(331,108),(273,126),(248,150),(210,146),(198,113),(189,71),(170,56)],
 "neck":(222,108),"tail": ([(42,67),(58,69),(59,95),(43,144),(22,170),(23,196),(0,216),(0,173),(24,151),(30,117)],(48,84)),
 "legs":[
 ([(44,145),(91,153),(91,175),(66,209),(51,246),(57,279),(62,295),(25,297),(22,271),(24,236),(35,206),(35,170)],((65,160),(42,219),(42,275))),
 ([(82,151),(120,151),(113,178),(98,211),(106,248),(120,266),(121,288),(84,290),(76,258),(70,224),(76,196)],((99,160),(84,218),(102,270))),
 ([(151,148),(195,142),(208,169),(199,210),(189,254),(203,281),(203,297),(161,297),(157,267),(156,223),(160,196)],((180,159),(177,216),(178,274))),
 ([(196,151),(231,146),(236,172),(231,205),(239,248),(257,272),(259,294),(223,294),(216,256),(209,216),(204,188)],((220,161),(222,218),(240,274)))],
 },
 "cow":{
 "body": [(43,72),(108,62),(213,70),(288,53),(323,93),(323,171),(295,217),(269,235),(228,229),(209,225),(166,234),(124,226),(91,222),(67,212),(41,180),(30,120)],
 "head": [(240,0),(397,0),(397,141),(345,160),(311,151),(283,152),(267,103),(246,73)],
 "neck":(288,126),"tail": ([(19,101),(45,95),(47,123),(32,168),(21,214),(28,250),(7,295),(0,284),(0,231),(11,199),(17,155)],(36,112)),
 "legs":[
 ([(34,196),(77,191),(79,224),(61,259),(52,305),(69,330),(72,353),(30,353),(26,328),(29,276),(29,237)],((57,211),(44,269),(48,332))),
 ([(73,215),(117,214),(125,244),(107,272),(117,306),(131,333),(130,352),(94,352),(86,327),(79,287),(78,254)],((99,230),(94,276),(113,332))),
 ([(190,206),(232,205),(247,230),(231,266),(228,303),(238,329),(239,353),(196,353),(190,328),(190,283),(197,250)],((215,219),(213,273),(216,332))),
 ([(238,209),(278,203),(288,235),(271,270),(273,302),(285,328),(285,353),(247,353),(242,330),(242,287),(245,251)],((263,221),(259,273),(266,332)))],
 }
}

@lru_cache(maxsize=32)
def animal_layer(name,key):
    spec=ANIMALS[name]
    poly=spec["legs"][key][0] if isinstance(key,int) else spec[key][0] if key=="tail" else spec[key]
    im=source(name).copy();mask=Image.new("L",im.size);ImageDraw.Draw(mask).polygon(poly,fill=255)
    from PIL import ImageChops
    im.putalpha(ImageChops.multiply(im.getchannel("A"),mask));return im

@lru_cache(maxsize=256)
def animal_sprite(name,height,facing,action,phase_i,amount_i,expression):
    src=source(name);size=(src.width+PAD*2,src.height+PAD*2);spec=ANIMALS[name]
    phase=phase_i/36;amt=amount_i/12 if action=="walk" else 0
    out=Image.new("RGBA",size)
    # Standing animals keep exact original body/feet. Move the neck and tail
    # subtly over the static image, without redrawing the fur or spots.
    if action!="walk":
        out.alpha_composite(src,(PAD,PAD))
    else:
        for i in (1,3,0,2):
            _,bones=spec["legs"][i];A=bones[0]
            dx,y=foot_target(phase+(0 if i in (0,3) else .5),bones[2][1],stride=42 if name=="calf" else 37)
            target=(bones[2][0]+dx*amt,lerp(bones[2][1],y,amt))
            out.alpha_composite(chain(animal_layer(name,i),size,bones,solve(bones,A,target,-1 if i<2 else 1),soft=18))
        out.alpha_composite(rigid(animal_layer(name,"body"),size,(0,0),(0,0)))
    # The calf's head is drawn with the same source pixels, move only a little.
    # On a resting animal apply a localized head motion via the legacy mesh
    # instead: a cutout over the static original would leave a double outline.
    if action=="walk":
        pivot=spec["neck"]
        out.alpha_composite(rigid(animal_layer(name,"head"),size,pivot,pivot,math.radians(2.2*math.sin(phase*TAU))))
        _,tail=spec["tail"]
        out.alpha_composite(rigid(animal_layer(name,"tail"),size,tail,tail,math.radians(8*math.sin(phase*TAU))))
    x0,y0,x1,y1=PAD-45,PAD-35,PAD+src.width+45,PAD+src.height+35
    out=out.crop((x0,y0,x1,y1));f=height/src.height
    out=out.resize((round(out.width*f),round(out.height*f)),Image.Resampling.LANCZOS)
    ax=round((45+src.width*.5)*f);ay=round((35+src.height)*f)
    if facing=="left":out=ImageOps.mirror(out);ax=out.width-ax
    return out,ax,ay
