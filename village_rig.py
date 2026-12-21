"""V0.4.2: original-art village character rigs with pinned garment roots.

Each profile is measured on its original PNG. One visible arm is articulated
with two bones from the garment cuff, the head/face uses a continuous mesh,
and exposed-leg profiles have an alternating lower-body pose. No limb is
fabricated by the renderer; a sleeve root stays painted beneath the moving arm.
The walk is a limited single-view cutout gait, not a multi-view full IK rig.
"""
import math
import hashlib
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageChops, ImageFilter
from animation import smooth
from rigging import PAD, chain, rigid, add, sub, rot, length, require_joint_attachment, alpha_connected_fraction

ASSETS=Path(__file__).resolve().parent/'assets'
# Coordinates are original PNG pixels. A moving arm is only the exposed skin
# below its garment cuff; the shirt/sari overlaps the root and stays intact.
# mouth=(x,y,width,height), head=(neck_x,neck_y), legs=(split_x,hip_y,ankle_y,stride)
PROFILES={
 'char_kid_boy':dict(file='characters/family/char_kid_boy.png',size=(191,483),arm=((153,220),(164,264),(173,307)),poly=[(145,212),(163,211),(169,230),(173,258),(182,284),(190,303),(190,328),(177,334),(160,330),(151,311),(155,288),(151,276),(145,260),(142,243),(141,228)],mouth=(114,134,16,6),neck=(100,164),eye=((88,100),(136,98)),legs=(94,286,463,23),radius=6),
 'char_kid_girl':dict(file='characters/family/char_kid_girl.png',size=(193,466),arm=((155,218),(166,258),(174,302)),poly=[(143,211),(157,208),(159,222),(162,233),(166,242),(171,258),(175,271),(182,278),(188,293),(192,309),(188,321),(180,328),(170,328),(160,316),(157,301),(154,285),(150,274),(145,261),(142,245),(139,226)],mouth=(113,130,15,6),neck=(99,158),eye=((91,91),(140,90)),legs=(98,392,450,12),radius=6),
 'char_father_village':dict(file='characters/family/char_father_village.png',size=(209,495),arm=((178,232),(186,270),(189,306)),poly=[(164,226),(188,226),(193,247),(198,271),(206,291),(208,310),(199,327),(184,331),(171,322),(165,309),(172,291),(168,273),(161,256),(159,240)],mouth=(116,87,14,4),neck=(103,109),eye=((96,61),(128,58)),legs=(108,336,470,21),radius=7),
 'char_grandmother':dict(file='characters/family/char_grandmother.png',size=(209,503),arm=((183,230),(192,273),(189,317)),poly=[(177,220),(191,222),(198,246),(201,270),(204,296),(207,320),(203,338),(191,346),(179,341),(176,323),(175,302),(173,281),(168,260),(165,246),(173,229)],mouth=(134,107,13,4),neck=(110,140),eye=((106,80),(148,76)),radius=6),
 'char_vegetable_seller':dict(file='characters/villagers_prof/char_vegetable_seller.png',size=(319,511),arm=((286,243),(295,284),(298,321)),poly=[(276,235),(295,234),(302,261),(306,283),(316,310),(319,330),(310,345),(294,348),(279,339),(278,323),(279,310),(277,291),(274,270),(271,248)],mouth=(223,110,15,4),neck=(208,137),eye=((194,73),(233,70)),legs=(199,362,485,20),radius=6),
 'char_teacher_female':dict(file='characters/villagers_prof/char_teacher_female.png',size=(184,505),arm=((148,207),(157,251),(166,304)),poly=[(141,199),(156,198),(158,219),(163,240),(169,270),(175,284),(180,304),(181,320),(176,340),(165,344),(151,335),(150,318),(150,305),(148,284),(141,264),(137,245),(132,226),(136,211)],mouth=(103,104,13,4),neck=(88,139),eye=((81,79),(118,78)),radius=6),
}
ART_SHA256={'char_kid_boy': '49538debb0d0a589ddc2b57c89db5642dd0e40b0e1a45f8c14994162d75bd13d', 'char_kid_girl': 'a6144426f4907f3ca5bdb5b4aa7aaba9b444fe6af5f932d7ba3cc5d28da64282', 'char_father_village': '5be9080e8410e4958ef7931bcf0335a0fab369fd7d33217e442ff68ed3ae5f51', 'char_grandmother': 'fe508edf53fd364226a5408d65efc9c6cf6fdc9db75a2a68ca57a5c1c3337821', 'char_vegetable_seller': 'cb1b479d43c2227cc6a9dc8235bd2879b653e4998f37180b84147a111c5de266', 'char_teacher_female': 'eec5ad03552da52952e255d9925f29842a4a0de9090a2b002681b987bd43fada'}
BASE_ACTIONS={'idle','talk','gesture','nod'}

def capabilities(name):
    p=PROFILES[name];return BASE_ACTIONS|({'walk'} if 'legs' in p else set())

@lru_cache(maxsize=6)
def source(name):
    p=PROFILES[name]
    path=ASSETS/p['file']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=ART_SHA256[name]:raise ValueError(f'{name}: artwork changed; rig requires re-registration')
    with Image.open(path) as im:img=im.convert('RGBA')
    if img.size!=p['size']:raise ValueError(f'{name}: image dimensions changed; joint profile requires review')
    return img

@lru_cache(maxsize=6)
def split_arm(name):
    p=PROFILES[name];img=source(name);mask=Image.new('L',img.size);ImageDraw.Draw(mask).polygon(p['poly'],fill=255)
    arm=img.copy();arm.putalpha(ImageChops.multiply(img.getchannel('A'),mask))
    # Retain an overlap at the cuff root, not a second copy of the moving hand.
    # A half-plane normal to the first bone defines the shoulder/cuff seam.
    a,b,_=p['arm'];v=sub(b,a);norm=length(v);yy,xx=np.ogrid[:img.height,:img.width]
    along=((xx-a[0])*v[0]+(yy-a[1])*v[1])/norm
    erase=np.asarray(mask,dtype=np.float32)*(np.clip((along-3)/3,0,1))
    base=img.copy();base.putalpha(ImageChops.multiply(img.getchannel('A'),Image.fromarray(np.uint8(255-erase),'L')))
    return base,arm

def arm_pose(name,action,phase,amount):
    """Two independent bone rotations; same cuff root and exact lengths."""
    a,b,c=PROFILES[name]['arm'];wave=math.sin(math.tau*phase)
    if action=='gesture': upper=-(.13+.10*(.5+.5*wave))*amount;lower=-(.45+.30*(.5+.5*wave))*amount
    elif action=='talk': upper=-(.045+.03*(.5+.5*wave))*amount;lower=-(.18+.18*(.5+.5*wave))*amount
    elif action=='walk': upper=.105*wave*amount;lower=.18*wave*amount
    else:upper=lower=0
    B=add(a,rot(sub(b,a),upper));C=add(B,rot(sub(c,b),upper+lower));return (a,B,C)

def facial_patch(img,name,mouth,blink,expression='neutral'):
    # Mouth coordinates are independently registered, not shared across faces.
    p=PROFILES[name];x,y,w,h=p['mouth'];im=img.copy();d=ImageDraw.Draw(im)
    if mouth>.10:
        hh=max(2,round(h*(.55+.95*mouth)));ww=max(4,round(w*(.66+.16*mouth)))
        d.ellipse((x-ww/2,y-hh/2,x+ww/2,y+hh/2),fill=(81,32,30,255))
        if hh>=4:d.arc((x-ww*.32,y-hh*.15,x+ww*.32,y+hh*.4),5,175,fill=(222,104,93,255),width=1)
    # Blinking covers only the eye socket, not the hair, glasses or brow.
    if blink>.55 and name!='char_grandmother':
        for ex,ey in p['eye']:
            skin=img.getpixel((ex,ey+9));
            if skin[3]>200:
                d.ellipse((ex-5,ey-3,ex+5,ey+3),fill=skin)
                d.line((ex-5,ey,ex,ey+1,ex+5,ey),fill=(77,49,34,255),width=1)
    return im

def gait_offsets(p,phase,amount):
    """Alternating stance/swing. At least one foot stays at original ground."""
    stride=p['legs'][3];out=[]
    for k in range(2):
        q=(phase+k*.5)%1
        if q<.60:dx=stride*(.5-q/.60);dy=0.
        else:
            z=(q-.60)/.40;dx=stride*(-.5+smooth(z));dy=-stride*.60*math.sin(math.pi*z)
        out.append((amount*dx,amount*dy))
    return out

def body_mesh(im,name,action,phase,amount):
    """Continuous inverse mesh below the fixed hips and above the neck.

    The garment/cuff is not moved. A lower-body deformation shares vertices
    across the entire silhouette, so knees, legs and feet cannot disconnect
    at an independently cut joint. A bounded head nod shares the neck seam.
    """
    p=PROFILES[name];w,h=im.size;off=(PAD,PAD);ow,oh=w+2*PAD,h+2*PAD
    src=Image.new('RGBA',(ow,oh));src.alpha_composite(im,off)
    head=p['neck'];wave=math.sin(math.tau*phase)
    moves=gait_offsets(p,phase,amount) if action=='walk' else None
    nx,ny=head;tilt=(.037 if action=='nod' else .013 if action=='talk' else .006)*wave*(amount if action in ('nod','talk') else 1)
    # Small rotation about measured neck, continuously tapered before shoulder.
    def inv(x,y):
        X,Y=x-PAD,y-PAD;dx=dy=0.
        k=smooth((ny+5-Y)/max(25,ny*.5))
        if k>0:
            q=rot((X-nx,Y-ny),-tilt*k);dx=q[0]-(X-nx);dy=q[1]-(Y-ny)
        if moves:
            sep,hip,ankle,stride=p['legs'];low=smooth((Y-hip)/max(1,ankle-hip))
            blend=smooth((X-(sep-24))/48)
            dx-=low*((1-blend)*moves[0][0]+blend*moves[1][0]);dy-=low*((1-blend)*moves[0][1]+blend*moves[1][1])
        return x+dx,y+dy
    xs=list(range(0,ow,12))+[ow];ys=list(range(0,oh,12))+[oh]
    coords={(x,y):inv(x,y) for y in ys for x in xs};mesh=[];min_area=1.
    for y,Y in zip(ys,ys[1:]):
        for x,X in zip(xs,xs[1:]):
            a,b,c,d=(coords[(x,y)],coords[(x,Y)],coords[(X,Y)],coords[(X,y)])
            # Positive area for all inverse-map cells; prevent mesh foldovers.
            det1=((b[1]-a[1])*(d[0]-a[0])-(b[0]-a[0])*(d[1]-a[1]))/((X-x)*(Y-y))
            det2=((c[1]-d[1])*(c[0]-b[0])-(c[0]-d[0])*(c[1]-b[1]))/((X-x)*(Y-y))
            min_area=min(min_area,det1,det2);mesh.append(((x,y,X,Y),a+b+c+d))
    if min_area<.18:raise ValueError(f'{name}: mesh foldover ({min_area:.3f})')
    return src.transform(src.size,Image.Transform.MESH,mesh,resample=Image.Resampling.BILINEAR),min_area

@lru_cache(maxsize=128)
def pose_source(name,action,phase_idx,amount_idx,mouth_idx,blink_idx,expression='neutral'):
    p=PROFILES[name];phase=phase_idx/36;amount=amount_idx/12;mouth=mouth_idx/6;blink=blink_idx/4
    if action not in capabilities(name):raise ValueError(f'{name}: unimplemented {action}')
    body,arm=split_arm(name);body=facial_patch(body,name,mouth,blink,expression)
    body,area=body_mesh(body,name,action,phase,amount)
    dst=arm_pose(name,action,phase,amount);src=p['arm'];size=body.size
    # Arm mesh is in the same padded source canvas as the fixed garment root.
    moved=chain(arm,size,src,dst,soft=10)
    overlap=require_joint_attachment(body,moved,dst[0],f'{name} cuff',radius=p['radius'],minimum=.28)
    result=Image.alpha_composite(body,moved)
    # A separated hand would be a fatal rig error. Tiny raster edge fragments
    # (<0.25% of opaque pixels) from silhouette resampling can be discarded.
    mask=result.getchannel('A').point(lambda v:255 if v>=128 else 0)
    total=mask.histogram()[255];seed=tuple(round(v+PAD) for v in p['neck'])
    if mask.getpixel(seed)!=255 or total==0:raise ValueError(f'{name}: missing connected neck')
    ImageDraw.floodfill(mask,seed,128,thresh=0)
    connected=mask.histogram()[128]/total
    if connected<.9975:raise ValueError(f'{name}: disconnected alpha ({connected:.5f})')
    if connected<1:
        keep=mask.point(lambda v:255 if v==128 else 0).filter(ImageFilter.MaxFilter(5))
        result.putalpha(ImageChops.multiply(result.getchannel('A'),keep))
    return result,overlap,area,dst

@lru_cache(maxsize=256)
def village_sprite(name,height,facing,action,phase_idx,amount_idx,mouth_idx,blink_idx,expression='neutral'):
    image,_,_,_=pose_source(name,action,phase_idx,amount_idx,mouth_idx,blink_idx,expression)
    w,h=PROFILES[name]['size'];scale=height/h
    ww=max(1,round(image.width*scale));hh=max(1,round(image.height*scale));im=image.resize((ww,hh),Image.Resampling.LANCZOS)
    # Logical sprite's feet remain anchored regardless of limb extents/padding.
    ax=round((PAD+w*.5)*scale);ay=round((PAD+h)*scale)
    if facing=='left':im=ImageOps.mirror(im);ax=ww-ax
    return im,ax,ay
