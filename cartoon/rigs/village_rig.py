"""V0.4.4: original-art village character rigs with pinned garment roots.

Each profile is measured on its original PNG. Both exposed arms are articulated
with two bones from the garment cuff, the head/face uses a continuous mesh,
and exposed-leg profiles have an alternating lower-body pose. No limb is
fabricated by the renderer; a sleeve root stays painted beneath the moving arm.
The walk is a limited single-view cutout gait, not a multi-view full IK rig.
"""
from cartoon.paths import PROJECT_ROOT
import math
import hashlib
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageChops, ImageFilter
from cartoon.rigs.animation import smooth
from cartoon.rigs.expansion_rig_profiles import HUMANS,ARM_SCALE,HUMAN_SHA256
from cartoon.rigs.royal_rig_profiles import ROYAL_HUMANS,ROYAL_ARM_SCALE,ROYAL_SHA256
from cartoon.rigs.posture import POSTURE_ACTIONS,SEATED,forward_point,warp
from cartoon.rigs import face_emotions
from cartoon.rigs.rigging import PAD, chain, rigid, add, sub, rot, length, require_joint_attachment, alpha_connected_fraction, compose_arm_depth, mark_connected

ASSETS=PROJECT_ROOT/'assets'
# Coordinates are original PNG pixels. A moving arm is only the exposed skin
# below its garment cuff; the shirt/sari overlaps the root and stays intact.
# mouth=(x,y,width,height), head=(neck_x,neck_y), legs=(split_x,hip_y,ankle_y,stride)
PROFILES={
 'char_kid_boy':dict(file='characters/family/char_kid_boy.png',size=(191,483),arm=((153,220),(164,264),(173,307)),poly=[(145,212),(163,211),(169,230),(173,258),(182,284),(190,303),(190,328),(177,334),(160,330),(151,311),(155,288),(151,276),(145,260),(142,243),(141,228)],mouth=(114,134,16,6),neck=(100,164),eye=((88,100),(136,98)),legs=(94,286,463,23),radius=6),
 'char_kid_girl':dict(file='characters/family/char_kid_girl.png',size=(193,466),arm=((155,218),(166,258),(174,302)),poly=[(143,211),(157,208),(159,222),(162,233),(166,242),(171,258),(175,271),(182,278),(188,293),(192,309),(188,321),(180,328),(170,328),(160,316),(157,301),(154,285),(150,274),(145,261),(142,245),(139,226)],mouth=(113,130,15,6),neck=(99,158),eye=((91,91),(140,90)),legs=(98,392,450,12),radius=6),
 'char_father_village':dict(file='characters/family/char_father_village.png',size=(209,495),arm=((178,232),(186,270),(189,306)),poly=[(164,226),(188,226),(193,247),(198,271),(206,291),(208,310),(199,327),(184,331),(171,322),(165,309),(172,291),(168,273),(161,256),(159,240)],mouth=(116,87,14,4),neck=(103,109),eye=((96,61),(128,58)),legs=(108,336,470,21),radius=7),
 'char_grandmother':dict(file='characters/family/char_grandmother.png',size=(209,503),arm=((183,230),(192,273),(189,317)),poly=[(177,220),(191,222),(198,246),(201,270),(204,296),(207,320),(203,338),(191,346),(179,341),(176,323),(175,302),(173,281),(168,260),(165,246),(173,229)],mouth=(134,107,13,4),neck=(110,140),eye=((106,80),(148,76)),legs=(112,390,487,10),radius=6),
 'char_vegetable_seller':dict(file='characters/villagers_prof/char_vegetable_seller.png',size=(319,511),arm=((286,243),(295,284),(298,321)),poly=[(276,235),(295,234),(302,261),(306,283),(316,310),(319,330),(310,345),(294,348),(279,339),(278,323),(279,310),(277,291),(274,270),(271,248)],mouth=(223,110,15,4),neck=(208,137),eye=((194,73),(233,70)),legs=(199,362,485,20),radius=6),
 'char_teacher_female':dict(file='characters/villagers_prof/char_teacher_female.png',size=(184,505),arm=((148,207),(157,251),(166,304)),poly=[(141,199),(156,198),(158,219),(163,240),(169,270),(175,284),(180,304),(181,320),(176,340),(165,344),(151,335),(150,318),(150,305),(148,284),(141,264),(137,245),(132,226),(136,211)],mouth=(103,104,13,4),neck=(88,139),eye=((81,79),(118,78)),legs=(94,388,490,11),radius=6),
}
# Source-left means the left side of the unmirrored PNG, not anatomical left.
LEFT_ARMS={
 'char_kid_boy':(((43,225),(28,267),(22,299)),[(31,216),(58,228),(50,247),(47,261),(42,276),(38,290),(42,304),(40,318),(31,333),(14,332),(0,318),(0,302),(9,285),(13,269),(20,248)]),
 'char_kid_girl':(((47,215),(34,259),(26,295)),[(37,209),(64,216),(58,234),(52,250),(47,267),(43,279),(42,291),(43,305),(38,318),(34,326),(15,330),(7,319),(7,300),(12,284),(19,266),(26,241)]),
 'char_father_village':(((26,234),(25,266),(25,302)),[(11,228),(39,229),(38,250),(37,270),(39,290),(47,305),(45,320),(34,333),(18,334),(7,322),(5,302),(10,283),(10,258)]),
 'char_grandmother':(((34,225),(21,269),(20,305)),[(18,215),(56,225),(48,244),(43,260),(39,282),(42,296),(45,316),(40,325),(33,329),(30,344),(12,345),(3,332),(3,308),(8,288),(10,267),(15,244)]),
 'char_vegetable_seller':(((111,244),(110,284),(112,320)),[(90,234),(132,240),(130,259),(128,280),(126,298),(131,311),(135,326),(129,337),(120,350),(102,348),(92,337),(89,320),(94,302),(98,284),(97,264)]),
 'char_teacher_female':(((31,220),(22,268),(17,304)),[(19,209),(49,218),(43,240),(37,261),(32,280),(33,292),(37,307),(37,327),(29,337),(17,341),(6,329),(3,311),(8,290),(11,269),(15,239)]),
}
for name,(joints,poly) in LEFT_ARMS.items():
    PROFILES[name]['left_arm']=joints;PROFILES[name]['left_poly']=poly

# Inspected the six original three-quarter right-facing portraits. These are
# SOURCE coordinates, not anatomical left/right or screen-facing labels.
# The camera-far exposed forearm is at source-right in each of these six.
# Explicit per-art registration prevents silently assuming depth for new art.
ARM_DEPTH_SIDES={
    'char_kid_boy':('right','left'),
    'char_kid_girl':('right','left'),
    'char_father_village':('right','left'),
    'char_grandmother':('right','left'),
    'char_vegetable_seller':('right','left'),
    'char_teacher_female':('right','left'),
}
CONTINUOUS_HUMANS={**HUMANS,**ROYAL_HUMANS}
CONTINUOUS_ARM_SCALE={**ARM_SCALE,**ROYAL_ARM_SCALE}
ALL_PROFILES={**PROFILES,**CONTINUOUS_HUMANS}

# Measured torso edge under the exposed forearm; reconstruct only the small
# newly uncovered garment strip using adjacent pixels of the same image row.
OCCLUDED_GARMENT={
 'char_kid_girl':[(248,58),(275,49),(302,39),(327,33)],
 'char_grandmother':[(238,50),(272,43),(303,36),(344,27)],
 'char_vegetable_seller':[(255,130),(292,129),(325,125),(350,119)],
 'char_teacher_female':[(234,47),(270,40),(302,34),(340,26)],
}
def arm_joints(name,side):
    return ALL_PROFILES[name]['left_arm' if side=='left' else 'arm']

ART_SHA256={'char_kid_boy': '49538debb0d0a589ddc2b57c89db5642dd0e40b0e1a45f8c14994162d75bd13d', 'char_kid_girl': 'a6144426f4907f3ca5bdb5b4aa7aaba9b444fe6af5f932d7ba3cc5d28da64282', 'char_father_village': '5be9080e8410e4958ef7931bcf0335a0fab369fd7d33217e442ff68ed3ae5f51', 'char_grandmother': 'fe508edf53fd364226a5408d65efc9c6cf6fdc9db75a2a68ca57a5c1c3337821', 'char_vegetable_seller': 'cb1b479d43c2227cc6a9dc8235bd2879b653e4998f37180b84147a111c5de266', 'char_teacher_female': 'eec5ad03552da52952e255d9925f29842a4a0de9090a2b002681b987bd43fada'}
ART_SHA256.update(HUMAN_SHA256)
ART_SHA256.update(ROYAL_SHA256)
BASE_ACTIONS={'idle','talk','gesture','nod','hold','bend','pick','give'}

def capabilities(name):
    p=ALL_PROFILES[name];base={'idle','talk','gesture','nod'} if name in CONTINUOUS_HUMANS else BASE_ACTIONS;return base|({'walk'} if 'legs' in p else set())|({'sit'} if name in SEATED else set())

@lru_cache(maxsize=6)
def source(name):
    p=ALL_PROFILES[name]
    path=ASSETS/p['file']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=ART_SHA256[name]:raise ValueError(f'{name}: artwork changed; rig requires re-registration')
    with Image.open(path) as im:img=im.convert('RGBA')
    if img.size!=p['size']:raise ValueError(f'{name}: image dimensions changed; joint profile requires review')
    return img

@lru_cache(maxsize=12)
def split_arm(name,side='right'):
    if name in CONTINUOUS_HUMANS:raise ValueError(f'{name}: continuous arm mesh, not cutout')
    p=ALL_PROFILES[name];img=source(name);mask=Image.new('L',img.size);ImageDraw.Draw(mask).polygon(p['left_poly' if side=='left' else 'poly'],fill=255)
    if side=='left':mask=mask.filter(ImageFilter.MaxFilter(7))
    arm=img.copy();arm.putalpha(ImageChops.multiply(img.getchannel('A'),mask))
    # Retain an overlap at the cuff root, not a second copy of the moving hand.
    # A half-plane normal to the first bone defines the shoulder/cuff seam.
    a,b,_=arm_joints(name,side);v=sub(b,a);norm=length(v);yy,xx=np.ogrid[:img.height,:img.width]
    along=((xx-a[0])*v[0]+(yy-a[1])*v[1])/norm
    erase=np.asarray(mask,dtype=np.float32)*(np.clip((along-3)/3,0,1))
    base=img.copy();base.putalpha(ImageChops.multiply(img.getchannel('A'),Image.fromarray(np.uint8(255-erase),'L')))
    if side=='left' and name in OCCLUDED_GARMENT:
        arr=np.asarray(base).copy();original=np.asarray(img);edge=OCCLUDED_GARMENT[name]
        for y in range(edge[0][0],edge[-1][0]+1):
            left=round(np.interp(y,[r[0] for r in edge],[r[1] for r in edge]))
            xs=np.where((erase[y]>0)&(np.arange(img.width)>=left))[0]
            if not len(xs):continue
            right=int(xs[-1])+12
            if right>=img.width or original[y,right,3]<200:continue
            for x in xs:
                if arr[y,x,3]<200:
                    arr[y,x]=original[y,right]
        base=Image.fromarray(arr,'RGBA')
    return base,arm

def arm_pose(name,action,phase,amount,side='right',holding=False):
    """Two independent bone rotations; same cuff root and exact lengths."""
    a,b,c=arm_joints(name,side);wave=math.sin(math.tau*(phase+(.5 if side=='left' else 0)));sign=-1 if side=='left' else 1
    if action=='give':
        upper=-.09-.18*amount;lower=-.22-.80*amount
        if side=='left':upper*=.55;lower*=.55
    elif action in ('pick','bend'):
        # Match the held pose throughout pickup/lowering, irrespective of
        # current ownership. This avoids an arm snap at the contact instant.
        upper=-.09;lower=-.22
    elif action=='sit':upper=-.14*amount;lower=-.38*amount
    elif holding or action=='hold': upper=-.09;lower=-.22
    elif action=='gesture': upper=-(.13+.10*(.5+.5*wave))*amount;lower=-(.45+.30*(.5+.5*wave))*amount
    elif action=='talk': upper=-(.045+.03*(.5+.5*wave))*amount;lower=-(.18+.18*(.5+.5*wave))*amount
    elif action=='walk': upper=.16*wave*amount;lower=.23*wave*amount;sign=1
    else:upper=lower=0
    if side=='left' and not holding and action not in ('hold','pick','bend','give','sit'):upper*=.72;lower*=.78
    upper*=sign*CONTINUOUS_ARM_SCALE.get(name,1.);lower*=sign*CONTINUOUS_ARM_SCALE.get(name,1.)
    B=add(a,rot(sub(b,a),upper));C=add(B,rot(sub(c,b),upper+lower));return (a,B,C)

def postured_arm_pose(name,action,phase,amount,side='right',holding=False):
    joints=arm_pose(name,action,phase,amount,side,holding)
    if action not in POSTURE_ACTIONS:return joints
    root=forward_point(name,ALL_PROFILES[name]['size'][1],action,round(amount*12),joints[0])
    delta=sub(root,joints[0])
    return tuple(add(j,delta) for j in joints)

# Only faces with unobstructed mouth/cheeks are approved for the expression
# overlay. Moustaches and glasses retain their original neutral face.
EXPRESSIVE={'char_kid_boy','char_kid_girl','char_teacher_female','char_school_boy','char_school_girl','char_pandit_pujari','char_queen','char_prince','char_princess'}
def painted_expressions(name):
    """Expressions drawn before V0.5.9. Their pixels must not change.
    'scared' used to repaint a moustached or bespectacled mouth with a cheek
    blot in this view (no story used it): it now bends the brows instead."""
    return {'neutral','happy','concerned'} if name in EXPRESSIVE else {'neutral'}

def expressions(name):
    # V0.5.9: every face also bends its painted brows (face_emotions).
    return painted_expressions(name)|face_emotions.FULL

def emotion_mouth(name,expression):
    """Mouth drawing for a new expression: a smile without a moustache
    becomes the concerned downturn or a small round mouth."""
    if expression in ('angry','sad','scared'):return 'concerned' if name in EXPRESSIVE else 'neutral'
    if expression=='surprised':return 'surprised' if name in EXPRESSIVE else 'neutral'
    return expression

def expressive_face(img,name,expression,mouth):
    if name in CONTINUOUS_HUMANS:return expansion_face(img,name,mouth,0,expression,draw_mouth=False)
    if expression=='neutral':return img
    p=ALL_PROFILES[name];x,y,w,h=p['mouth'];im=img.copy()
    if expression=='happy':
        # Soft cheek blush; keep the original painted smile and eye detail.
        overlay=Image.new('RGBA',im.size);d=ImageDraw.Draw(overlay)
        for dx,dy in ((-24,-12),(25,-14)):
            cx,cy=x+dx,y+dy
            if im.getpixel((cx,cy))[3]>200:d.ellipse((cx-6,cy-3,cx+6,cy+3),fill=(230,85,72,75))
        return Image.alpha_composite(im,overlay.filter(ImageFilter.GaussianBlur(2)))
    # Replace only the painted smile area with locally sampled cheek shading;
    # preserve nose, eyes, face outline and original transparent background.
    rx,ry=(23,14) if name!='char_teacher_female' else (19,10)
    mask=Image.new('L',im.size);d=ImageDraw.Draw(mask);d.ellipse((x-rx-1,y-ry-1,x+rx+1,y+ry+1),fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(1.2));mask=ImageChops.multiply(mask,im.getchannel('A'))
    a=np.array(im);out=a.copy()
    left=a[y,x-rx-3,:3].astype(float);right=a[y-2,x+rx+2,:3].astype(float)
    for xx in range(x-rx-4,x+rx+5):
        z=(xx-(x-rx-4))/(2*rx+8);rgb=np.clip(left*(1-z)+right*z,0,255).astype(np.uint8)
        out[y-ry-4:y+ry+5,xx,:3]=rgb
    im=Image.composite(Image.fromarray(out,'RGBA'),im,mask)
    d=ImageDraw.Draw(im)
    if expression=='surprised':
        # V0.5.9: a small round mouth in place of the smile.
        return face_emotions.round_mouth(im,x,y+1,p['mouth'][2],p['mouth'][3])
    # A small downturn signifies concern, preserving the original eyebrows.
    d.arc((x-10,y-3,x+10,y+7),200,340,fill=(105,49,34,255),width=2)
    return im

def expansion_face(img,name,mouth,blink,expression,draw_mouth=True):
    """Small registered face patches; never warp the eyes/moustache/hair.
    Mouth width/opening are proportional to the actual original smile.
    """
    p=CONTINUOUS_HUMANS[name];im=img.copy();x,y,w,h=p['mouth'];l,t,r,b=p['mouth_box']
    if draw_mouth and (mouth>.12 or expression in ('concerned','surprised')):
        # Fill the old mouth in the measured mouth-only region with adjacent
        # cheek/chin colour; keep the moustache above the lower-lip boundary.
        mask=Image.new('L',im.size);d=ImageDraw.Draw(mask)
        d.rounded_rectangle((l,t,r,b),radius=3,fill=255)
        mask=ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(.8)),img.getchannel('A'))
        arr=np.array(im);patch=arr.copy()
        # Explicit cheek samples are used when the default patch touches
        # a painted jaw outline (e.g. the royal prince).
        (sx1,sy1),(sx2,sy2)=p.get('mouth_samples',((max(0,l-2),min(img.height-1,b+2)),(min(img.width-1,r+2),min(img.height-1,b+2))))
        c1=arr[sy1,sx1,:3].astype(float)
        c2=arr[sy2,sx2,:3].astype(float)
        for xx in range(l-2,r+3):
            if 0<=xx<img.width:
                z=(xx-l+2)/(r-l+4);patch[max(0,t-2):b+3,xx,:3]=np.uint8(np.clip(c1*(1-z)+c2*z,0,255))
        im=Image.composite(Image.fromarray(patch,'RGBA'),im,mask);d=ImageDraw.Draw(im)
        if mouth>.12:
            hh=max(2,round(h*(.45+mouth*.78)));ww=max(6,round(w*(.60+.40*mouth)))
            d.ellipse((x-ww/2,y-hh/2,x+ww/2,y+hh/2),fill=(78,29,27,255))
            if hh>=5:d.arc((x-ww*.32,y-hh*.10,x+ww*.32,y+hh*.42),0,180,fill=(224,105,86,255),width=2)
        elif expression=='concerned':
            d.arc((x-w*.42,y-2,x+w*.42,y+5),190,350,fill=(106,52,32,255),width=2)
        elif expression=='surprised':
            im=face_emotions.round_mouth(im,x,y,w,h);d=ImageDraw.Draw(im)
        else:
            d.arc((x-w*.45,y-5,x+w*.45,y+3),5,175,fill=(105,47,30,255),width=2)
    if expression=='happy':
        overlay=Image.new('RGBA',im.size);d=ImageDraw.Draw(overlay)
        for dx in (-24,24):
            cx=x+dx;cy=y-8
            if 0<=cx<img.width and img.getpixel((cx,cy))[3]>210:d.ellipse((cx-5,cy-3,cx+5,cy+3),fill=(222,79,67,75))
        im=Image.alpha_composite(im,overlay.filter(ImageFilter.GaussianBlur(1.5)))
    # Preserve the male teacher's painted glasses and any moustache geometry.
    if blink>.55 and name!='char_teacher_male':
        d=ImageDraw.Draw(im)
        for ex,ey in p['eye']:
            skin=img.getpixel((ex,min(img.height-1,ey+12)))
            if skin[3]>200:
                d.ellipse((ex-6,ey-4,ex+6,ey+4),fill=skin)
                d.line((ex-6,ey,ex,ey+1,ex+6,ey),fill=(80,48,34,255),width=1)
    return im

def facial_patch(img,name,mouth,blink,expression='neutral'):
    expression,shift=face_emotions.split(expression)
    if shift or expression not in painted_expressions(name):
        # V0.5.9: brows, lids and gaze first, then the usual mouth and blink.
        img=face_emotions.emote(img,ALL_PROFILES[name]['eye'],expression,shift,key=name)
        if expression not in painted_expressions(name):expression=emotion_mouth(name,expression)
    # Mouth coordinates are independently registered, not shared across faces.
    if name in CONTINUOUS_HUMANS:return expansion_face(img,name,mouth,blink,expression)
    p=ALL_PROFILES[name];x,y,w,h=p['mouth'];im=expressive_face(img,name,expression,mouth);d=ImageDraw.Draw(im)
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
    p=ALL_PROFILES[name];w,h=im.size;off=(PAD,PAD);ow,oh=w+2*PAD,h+2*PAD
    src=Image.new('RGBA',(ow,oh));src.alpha_composite(im,off)
    head=p['neck'];wave=math.sin(math.tau*phase)
    moves=gait_offsets(p,phase,amount) if action=='walk' else None
    nx,ny=head;tilt=(.037 if action=='nod' else .013 if action=='talk' else .006)*wave*(amount if action in ('nod','talk') else 1)
    if action in POSTURE_ACTIONS or action=='give':tilt=0.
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

def expansion_arm_mesh(image,name,action,phase,amount):
    """Connected full-silhouette inverse skinning for occluded arm art.

    A cut-and-paste arm would remove a strip of the shirt/skirt behind the
    painted hand. Here both measured arm targets influence one continuous
    mesh; no holes are erased or reconstructed. Small garment deformation
    is intentional, and every mesh cell must retain positive area.
    """
    p=CONTINUOUS_HUMANS[name];width,height=image.size
    targets={side:arm_pose(name,action,phase,amount,side) for side in ('left','right')}
    def ease(v):
        v=np.clip(v,0,1);return v*v*(3-2*v)
    def displacement(x,y):
        dx=np.zeros_like(x);dy=np.zeros_like(y)
        X=x-PAD;Y=y-PAD
        for side,dst in targets.items():
            src=arm_joints(name,side)
            ys=np.array([j[1] for j in src])
            cx=np.interp(Y,ys,[j[0] for j in src])
            # Interpolate exactly through the measured elbow and wrist;
            # preserve a complete painted hand below the wrist.
            ddx=np.interp(Y,ys,[d[0]-o[0] for o,d in zip(src,dst)])
            ddy=np.interp(Y,ys,[d[1]-o[1] for o,d in zip(src,dst)])
            gate=1-ease((Y-ys[-1]-21)/35)
            inside= (X-cx) if side=='left' else (cx-X)
            weight=(1-ease((inside-7)/64))*gate
            dx+=weight*ddx;dy+=weight*ddy
        return dx,dy
    xs=np.array(list(range(0,width,8))+[width],dtype=float)
    ys=np.array(list(range(0,height,8))+[height],dtype=float)
    X,Y=np.meshgrid(xs,ys);U=X.copy();V=Y.copy()
    for _ in range(20):
        dx,dy=displacement(U,V);U=X-dx;V=Y-dy
    dx,dy=displacement(U,V)
    residual=float(np.max(np.hypot(U+dx-X,V+dy-Y)))
    if residual>.65:raise ValueError(f'{name}: arm inverse failed {residual:.3f}px')
    mesh=[];area=1.
    for iy,(y,Y2) in enumerate(zip(ys,ys[1:])):
        for ix,(x,X2) in enumerate(zip(xs,xs[1:])):
            a,b,c,d=[(float(U[j,k]),float(V[j,k])) for j,k in ((iy,ix),(iy+1,ix),(iy+1,ix+1),(iy,ix+1))]
            det1=((b[1]-a[1])*(d[0]-a[0])-(b[0]-a[0])*(d[1]-a[1]))/((X2-x)*(Y2-y))
            det2=((c[1]-d[1])*(c[0]-b[0])-(c[0]-d[0])*(c[1]-b[1]))/((X2-x)*(Y2-y))
            area=min(area,det1,det2)
            mesh.append(((int(x),int(y),int(X2),int(Y2)),a+b+c+d))
    if area<.28:raise ValueError(f'{name}: arm mesh foldover {area:.4f}')
    out=image.transform(image.size,Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    alpha=np.asarray(out.getchannel('A'));coverage=1.
    for side,points in targets.items():
        for ptx,pty in points:
            x=round(ptx+PAD);y=round(pty+PAD);region=alpha[y-2:y+3,x-2:x+3]
            coverage=min(coverage,float(np.mean(region>=128)))
    if coverage<.60:raise ValueError(f'{name}: painted cuff/elbow/wrist coverage {coverage:.3f}')
    return out,coverage,area,targets['right']

def expansion_pose(name,action,phase,amount,mouth,blink,expression):
    body=facial_patch(source(name),name,mouth,blink,expression)
    body,area=body_mesh(body,name,action,phase,amount)
    body,coverage,arm_area,dst=expansion_arm_mesh(body,name,action,phase,amount)
    conn=alpha_connected_fraction(body,CONTINUOUS_HUMANS[name]['neck'])
    if conn<.9975:raise ValueError(f'{name}: disconnected continuous arm mesh {conn:.5f}')
    # Clean only negligible, isolated antialias fringe after warp.
    if conn<1.:
        mask=body.getchannel('A').point(lambda v:255 if v>=128 else 0)
        mark_connected(mask, tuple(round(v+PAD) for v in CONTINUOUS_HUMANS[name]['neck']))
        keep=mask.point(lambda v:255 if v==128 else 0).filter(ImageFilter.MaxFilter(5))
        body.putalpha(ImageChops.multiply(body.getchannel('A'),keep))
    return body,coverage,min(area,arm_area),dst

def cutout_depth_layers(name,action,phase_idx,amount_idx,mouth_idx,blink_idx,expression='neutral',held=()):
    p=ALL_PROFILES[name];phase=phase_idx/36;amount=amount_idx/12;mouth=mouth_idx/6;blink=blink_idx/4
    if held and name in CONTINUOUS_HUMANS:raise ValueError(f'{name}: grip has not been registered')
    if action not in capabilities(name):raise ValueError(f'{name}: unimplemented {action}')
    if face_emotions.split(expression)[0] not in expressions(name):raise ValueError(f'{name}: unimplemented expression {expression}')
    if name not in ARM_DEPTH_SIDES:raise ValueError(f'{name}: separate arm depth not registered')
    if action=='walk' and not held and amount_idx:
        from cartoon.rigs.village_shoulders import walking_layers
        return walking_layers(name,phase,amount,mouth,blink,expression)
    body,arm=split_arm(name);left_body,left_arm=split_arm(name,'left')
    right_alpha=body.getchannel('A');body=left_body.copy();body.putalpha(ImageChops.darker(right_alpha,left_body.getchannel('A')))
    body=facial_patch(body,name,mouth,blink,expression)
    body,area=body_mesh(body,name,action,phase,amount)
    body,posture_area=warp(body,name,p['size'][1],action,amount_idx);area=min(area,posture_area)
    dst=postured_arm_pose(name,action,phase,amount,holding='right' in held);size=body.size
    moved_arms={};overlap=1.
    for side,arm_image in (('right',arm),('left',left_arm)):
        joints=postured_arm_pose(name,action,phase,amount,side,side in held)
        moved=chain(arm_image,size,arm_joints(name,side),joints,soft=10)
        overlap=min(overlap,require_joint_attachment(body,moved,joints[0],f'{name} {side} cuff',radius=p['radius'],minimum=.28))
        moved_arms[side]=moved
    far,near=ARM_DEPTH_SIDES[name]
    return body,moved_arms[far],moved_arms[near],overlap,area,dst

# The final resized sprites have their own cache. Keep a short history of
# the much larger padded originals for nearby height and facing changes.
@lru_cache(maxsize=16)
def pose_source(name,action,phase_idx,amount_idx,mouth_idx,blink_idx,expression='neutral',held=()):
    p=ALL_PROFILES[name];phase=phase_idx/36;amount=amount_idx/12;mouth=mouth_idx/6;blink=blink_idx/4
    if held and name in CONTINUOUS_HUMANS:raise ValueError(f'{name}: grip has not been registered')
    if action not in capabilities(name):raise ValueError(f'{name}: unimplemented {action}')
    if face_emotions.split(expression)[0] not in expressions(name):raise ValueError(f'{name}: unimplemented expression {expression}')
    if name in CONTINUOUS_HUMANS:return expansion_pose(name,action,phase,amount,mouth,blink,expression)
    body,far,near,overlap,area,dst=cutout_depth_layers(name,action,phase_idx,amount_idx,mouth_idx,blink_idx,expression,held)
    result=compose_arm_depth(body,far,near)
    # A separated hand would be a fatal rig error. Tiny raster edge fragments
    # (<0.25% of opaque pixels) from silhouette resampling can be discarded.
    mask=result.getchannel('A').point(lambda v:255 if v>=128 else 0)
    total=mask.histogram()[255];seed=tuple(round(v+PAD) for v in forward_point(name,p['size'][1],action,amount_idx,p['neck']))
    if mask.getpixel(seed)!=255 or total==0:raise ValueError(f'{name}: missing connected neck')
    connected=mark_connected(mask,seed)/total
    if connected<.9975:raise ValueError(f'{name}: disconnected alpha ({connected:.5f})')
    if connected<1:
        keep=mask.point(lambda v:255 if v==128 else 0).filter(ImageFilter.MaxFilter(5))
        result.putalpha(ImageChops.multiply(result.getchannel('A'),keep))
    return result,overlap,area,dst

@lru_cache(maxsize=256)
def village_sprite(name,height,facing,action,phase_idx,amount_idx,mouth_idx,blink_idx,expression='neutral',held=()):
    image,_,_,_=pose_source(name,action,phase_idx,amount_idx,mouth_idx,blink_idx,expression,held)
    w,h=ALL_PROFILES[name]['size'];scale=height/h
    ww=max(1,round(image.width*scale));hh=max(1,round(image.height*scale));im=image.resize((ww,hh),Image.Resampling.LANCZOS)
    # Logical sprite's feet remain anchored regardless of limb extents/padding.
    ax=round((PAD+w*.5)*scale);ay=round((PAD+h)*scale)
    if facing=='left':im=ImageOps.mirror(im);ax=ww-ax
    return im,ax,ay

def grip_socket(name,height,facing,action,phase_idx,amount_idx,side,held=()):
    """Palm socket in resized sprite pixel coordinates, following the distal bone."""
    if name in CONTINUOUS_HUMANS:raise ValueError(f'{name}: grip has not been registered')
    a,b,c=postured_arm_pose(name,action,phase_idx/36,amount_idx/12,side,side in held)
    v=sub(c,b);l=length(v);p=add(c,(v[0]*8/l,v[1]*8/l))
    w,h=ALL_PROFILES[name]['size'];scale=height/h;ww=round((w+2*PAD)*scale)
    x=round((p[0]+PAD)*scale);y=round((p[1]+PAD)*scale)
    return (ww-x if facing=='left' else x,y)
