"""V0.4.17 first real painted turnaround: char_kid_boy.

The original three-quarter rig remains the default. New source-specific
front, profile and rear artwork is loaded only on an explicit character_view.
Profile travel uses separate two-bone leg/flat-foot and shoulder arm layers.
The neutral profile contains one visible leg/arm: its occluded counterparts
are reconstructed from the same character's painted layers, not from another
character. Front/rear steps are projected 2D mesh animation, not 3D IK.
"""
from cartoon.paths import PROJECT_ROOT
from pathlib import Path
from functools import lru_cache
import hashlib,math
import numpy as np
from PIL import Image,ImageDraw,ImageChops,ImageOps,ImageFilter
from cartoon.rigs.rigging import PAD,add,sub,rot,length,chain,rigid,solve,require_joint_attachment,compose_arm_depth,alpha_connected_fraction
from cartoon.rigs.stride_rig import foot_motion
from cartoon.rigs.village_gait import smooth
ASSETS=PROJECT_ROOT/'assets'
VIEWS=('front','side','back')
PROFILES={'char_kid_boy':{
 'front':('characters/views/kid_boy/front.png',(194,483),'7da66e3e77e39d727f57e59cf26ac4352099127a6cf0e467e525ab89304b0190'),
 'side':('characters/views/kid_boy/side.png',(165,483),'db98b4b95760431c6804ce8d0eb0a548e36eeee535a79bab066ebf335109327d'),
 'back':('characters/views/kid_boy/back.png',(193,483),'82f4256d063957cc29edbdbf1a421cce7d9ea9892233b840bf903af92e781ede'),
}}
from cartoon.views.turnaround_art import ART
from cartoon.rigs.village_turnaround_rigs import RIGS,side_pose
PROFILES.update(ART)
STRIDE=72.
STANCE=.60
DEPTH_FACTOR=1.65
SIDE_LEG=((89,301),(83,380),(80,445))
SIDE_ARM=((79,185),(77,260),(86,299))
SIDE_NECK=(85,156)
ARM_POLY=[(69,164),(91,170),(101,182),(105,205),(103,232),(96,235),(95,257),(94,281),(99,298),(105,312),(107,323),(106,327),(99,327),(98,336),(92,344),(86,346),(79,344),(73,340),(67,333),(65,318),(66,313),(68,295),(65,279),(61,260),(60,242),(60,233),(53,233),(54,221),(56,202),(60,183)]
def spec(name,view):
    return PROFILES[name][view]

@lru_cache(maxsize=12)
def source(name,view):
    rel,size,sha=spec(name,view);path=ASSETS/rel
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError(f'{name}/{view}: turnaround art changed')
    with Image.open(path) as img:
        if img.size!=size or img.mode!='RGBA':raise ValueError(f'{name}/{view}: registered dimensions or alpha changed')
        return img.copy()

def validate_assets(name,root=ASSETS):
    for view,(rel,size,sha) in PROFILES[name].items():
        p=Path(root)/rel
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=sha:raise ValueError(f'{name}/{view}: missing or changed turnaround asset')
        with Image.open(p) as img:
            if img.size!=size or img.mode!='RGBA' or img.getchannel('A').getextrema()[0]!=0:raise ValueError(f'{name}/{view}: invalid turnaround image')

def select_view(actor):
    view=actor.get('character_view','three_quarter')
    facing=actor.get('facing','right')
    if view!='auto':return view,facing if view in ('side','three_quarter') else 'right'
    state=actor.get('_walk_state')
    if not state or 'heading' not in state:raise ValueError('automatic view needs resolved walk path')
    dx,dy=state['heading']
    if abs(dx)>=abs(dy)*DEPTH_FACTOR:return 'side','right' if dx>=0 else 'left'
    return ('front' if dy>=0 else 'back'),'right'

def phase_from_path(state,name='char_kid_boy'):
    stride=RIGS[name]['stride'] if name in RIGS else STRIDE
    h=spec(name,'side')[1][1]
    return (state['distance_heights']/(stride/h/STANCE))%1.

def _cut(im,mask):
    out=im.copy();out.putalpha(ImageChops.multiply(im.getchannel('A'),mask));return out
def _band(im,y1,y2):
    m=Image.new('L',im.size);ImageDraw.Draw(m).rectangle((0,y1,im.width-1,y2),fill=255)
    return _cut(im,m)
def _shade(im,factor):
    ar=np.array(im);ar[:,:,:3]=np.uint8(ar[:,:,:3].astype(float)*factor)
    return Image.fromarray(ar,'RGBA')

@lru_cache(maxsize=4)
def side_layers(name):
    im=source(name,'side');w,h=im.size
    m=Image.new('L',im.size);ImageDraw.Draw(m).polygon(ARM_POLY,fill=255)
    arm=_cut(im,m)
    # Recover occluded narrow shirt/shorts using the same source row's
    # intact right-hand fabric. Retain the original exterior alpha.
    src=np.array(im);ar=src.copy()
    ma=np.asarray(m.filter(ImageFilter.MaxFilter(7)))>0
    ix=np.arange(w)
    for y in range(174,350):
        row=src[y].astype(int);r,g,b=row[:,0],row[:,1],row[:,2]
        garment=(r>125)&(r>g+45)&(g>b+12) if y<294 else (b>r+18)&(b>=g-5)&(g>40)
        valid=np.flatnonzero((row[:,3]>180)&(~ma[y])&garment)
        if not len(valid):
            sample=src[200 if y<294 else 352,110:120,:3]
            lc=rc=np.median(sample,axis=0)
        else:
            lefts=valid[valid<67];rights=valid[valid>=100]
            lc=np.median(row[lefts[-5:],:3],axis=0) if len(lefts) else np.median(row[valid[-5:],:3],axis=0)
            rc=np.median(row[rights[:5],:3],axis=0) if len(rights) else np.median(row[valid[-5:],:3],axis=0)
        opaque=np.flatnonzero(row[:,3]>100)
        if not len(opaque):continue
        left=int(opaque[0])
        for x in np.flatnonzero(ma[y] & (row[:,3]>0)):
            mix=max(0.,min(1.,(x-60)/50))
            c=((1-mix)*lc+mix*rc)*(.55+.45*min(1.,max(0.,(x-left)/4)))
            # Shirt hem remains clearly separated from the blue waistband.
            if 291<=y<=293:c*=.62+.12*(293-y)
            ar[y,x,:3]=np.uint8(c)
    repaired=Image.fromarray(ar,'RGBA')
    body=_band(repaired,0,295)
    leg=_band(repaired,283,452);foot=_band(repaired,438,482)
    pelvis=_band(repaired,282,319);pa=np.array(pelvis)
    for y in range(307,320):pa[y,:,3]=np.uint8(pa[y,:,3]*(319-y)/12)
    pelvis=Image.fromarray(pa,'RGBA')
    return body,arm,leg,foot,pelvis

def side_kinematics(phase,amount):
    a=amount
    targets=[]
    for i in range(2):
        dx,dy,stance=foot_motion((phase+i*.5)%1,STRIDE,21)
        target=add(SIDE_LEG[2],(a*dx,a*dy-(3*a if i==0 else 0)))
        targets.append((target,stance))
    # Minimum pelvis lowering to keep the most extended leg within reach;
    # less crouch at midstance than a fixed knee bend.
    reach=length(sub(SIDE_LEG[1],SIDE_LEG[0]))+length(sub(SIDE_LEG[2],SIDE_LEG[1]))-1.3*a
    drop=max(0.,*(target[1]-SIDE_LEG[0][1]-math.sqrt(max(1.,reach**2-(target[0]-SIDE_LEG[0][0])**2)) for target,stance in targets))
    delta=(0.,drop+.9*a)
    legs=[];arms=[]
    for i in range(2): # camera-far first, near last
        q=(phase+i*.5)%1
        target,stance=targets[i]
        root=add(SIDE_LEG[0],delta)
        pose=solve(SIDE_LEG,root,target,-1)
        wave=math.cos(math.tau*(q-.04))
        R=add(SIDE_ARM[0],delta)
        upper=.48*wave*a;lower=(-.06-.11*max(0.,-wave))*a
        B=add(R,rot(sub(SIDE_ARM[1],SIDE_ARM[0]),upper));C=add(B,rot(sub(SIDE_ARM[2],SIDE_ARM[1]),upper+lower))
        legs.append((pose,target,stance));arms.append((R,B,C))
    return delta,tuple(legs),tuple(arms)

def side_depth_layers(name,phase_i,amount_i):
    p=phase_i/48;a=amount_i/16;im=source(name,'side');size=(im.width+PAD*2,im.height+PAD*2)
    body,arm,leg,foot,pelvis=side_layers(name)
    delta,legs,arms=side_kinematics(p,a)
    torso=rigid(body,size,(0,0),delta)
    out=Image.new('RGBA',size);min_overlap=1.;contact=0.
    for i,(dst,target,stance) in enumerate(legs):
        leg_src=_shade(leg,.84) if i==0 else leg;foot_src=_shade(foot,.84) if i==0 else foot
        motion=chain(leg_src,size,SIDE_LEG,dst,soft=14)
        # Keep upper thigh beneath pelvis, remove only its hidden top flap.
        yy,xx=np.ogrid[:size[1],:size[0]]
        y=yy-PAD-delta[1];x=xx-PAD
        extent=np.maximum(0,(y-301)*1.25)
        edge=np.minimum(np.minimum(y-284,x-(53-extent)),(134+extent)-x)
        mask=np.clip((edge+.6)/1.2,0,1)
        motion.putalpha(ImageChops.multiply(motion.getchannel('A'),Image.fromarray(np.uint8(mask*255),'L')))
        turn=0. if stance else -.15*math.sin(math.tau*(p+i*.5))*a
        shoe=rigid(foot_src,size,SIDE_LEG[2],dst[2],turn)
        min_overlap=min(min_overlap,require_joint_attachment(motion,shoe,dst[2],f'profile ankle {i}',radius=8,minimum=.12))
        if stance:contact=max(contact,length(sub(dst[2],target)))
        out.alpha_composite(motion);out.alpha_composite(shoe)
    out.alpha_composite(rigid(pelvis,size,(0,0),delta))
    out.alpha_composite(torso)
    moved=[]
    for i,dst in enumerate(arms):
        orig=_shade(arm,.84) if i==0 else arm
        layer=chain(orig,size,SIDE_ARM,dst,soft=12)
        min_overlap=min(min_overlap,require_joint_attachment(torso,layer,dst[0],f'profile shoulder {i}',radius=8,minimum=.12))
        moved.append(layer)
    return out,moved[0],moved[1],min_overlap,contact

def depth_foot_offsets(view,phase,amount,name="char_kid_boy"):
    result=[]
    direction=1 if view=='front' else -1
    for i in range(2):
        stride,lift=RIGS[name]["depth"][2:] if name in RIGS else (STRIDE/DEPTH_FACTOR,15)
        dx,dy,stance=foot_motion(phase+i*.5,stride,lift)
        result.append((direction*dx*amount+dy*amount,stance))
    return result

def depth_warp(name,view,phase,amount):
    """Front/rear: continuous silhouette. Alternating projected stance,
    swing lift, tiny opposing arm foreshortening and pelvis transfer."""
    im=source(name,view);w,h=im.size;ow,oh=w+PAD*2,h+PAD*2
    src=Image.new('RGBA',(ow,oh));src.alpha_composite(im,(PAD,PAD))
    xs=list(range(0,ow,8))+[ow];ys=list(range(0,oh,8))+[oh]
    X,Y=np.meshgrid(np.array(xs,float)-PAD,np.array(ys,float)-PAD)
    x=X.copy();y=Y.copy()
    feet=depth_foot_offsets(view,phase,amount,name)
    hip,ankle=RIGS[name]["depth"][:2] if name in RIGS else (293,444)
    sway=2.7*math.sin(math.tau*phase)*amount
    bob=(-2.3+2.3*math.cos(2*math.tau*phase))*amount
    for _ in range(8):
        leg=smooth((y-hip)/(ankle-hip))
        left=1.-smooth((x-(w/2-17 if name in RIGS else 80))/34)
        leg_offset=left*feet[0][0]+(1-left)*feet[1][0]
        # Arms compress/extend subtly in screen projection without fabricating
        # a side-facing arm silhouette in front or back.
        arms=smooth((np.abs(x-w/2)-42)/33)*smooth((y-182)/85)*(1-smooth((y-330)/22))
        arm_y=7*math.cos(math.tau*phase)*amount*(2*left-1)*arms
        x=X-sway*(1-leg)*smooth((y-160)/110)
        y=Y-(bob*(1-leg)+leg*leg_offset+arm_y)
    x+=PAD;y+=PAD
    xx=np.diff(xs)[None,:];yy=np.diff(ys)[:,None]
    a,b,c,d=x[:-1,:-1],x[1:,:-1],x[1:,1:],x[:-1,1:];A,B,C,D=y[:-1,:-1],y[1:,:-1],y[1:,1:],y[:-1,1:]
    area=float(min((((B-A)*(d-a)-(b-a)*(D-A))/(xx*yy)).min(),(((C-D)*(c-b)-(c-d)*(C-B))/(xx*yy)).min(),1.))
    if area<.18:raise ValueError(f'{name}/{view}: depth mesh foldover {area}')
    mesh=[]
    for j,(top,bottom) in enumerate(zip(ys,ys[1:])):
        for i,(left,right) in enumerate(zip(xs,xs[1:])):
            pts=((j,i),(j+1,i),(j+1,i+1),(j,i+1))
            mesh.append(((left,top,right,bottom),tuple(v for pt in pts for v in (float(x[pt]),float(y[pt])))))
    return src.transform(src.size,Image.Transform.MESH,mesh,resample=Image.Resampling.BILINEAR),area

@lru_cache(maxsize=192)
def pose_source(name,view,phase_i,amount_i):
    im=source(name,view);size=(im.width+PAD*2,im.height+PAD*2)
    if not amount_i:
        out=Image.new('RGBA',size);out.alpha_composite(im,(PAD,PAD));return out,1.,0.
    if view=='side' and name in RIGS:
        out,overlap,error,neck=side_pose(name,phase_i/48,amount_i/16)
    elif view=='side':
        body,far,near,overlap,error=side_depth_layers(name,phase_i,amount_i)
        out=compose_arm_depth(body,far,near);delta=side_kinematics(phase_i/48,amount_i/16)[0]
        neck=add(SIDE_NECK,delta)
    else:
        out,overlap=depth_warp(name,view,phase_i/48,amount_i/16);error=0.
        neck=(im.width/2,154)
    conn=alpha_connected_fraction(out,neck)
    if conn<(.985 if name in RIGS else .996):raise ValueError(f'{name}/{view}: disconnected pose {conn:.5f}')
    if conn<1.:
        mask=out.getchannel('A').point(lambda v:255 if v>=128 else 0)
        seed=tuple(round(v+PAD) for v in neck);ImageDraw.floodfill(mask,seed,128,thresh=0)
        keep=mask.point(lambda v:255 if v==128 else 0).filter(ImageFilter.MaxFilter(5))
        out.putalpha(ImageChops.multiply(out.getchannel('A'),keep))
    return out,overlap,error

def head_delta(name,view,phase_i,amount_i):
    """Exact head translation of a cached pose, for face registration."""
    if not amount_i:return 0.,0.
    p=phase_i/48;a=amount_i/16
    if view=='side':
        if name in RIGS:
            from cartoon.rigs.village_turnaround_rigs import kinematics
            return kinematics(name,p,a)[0]
        return side_kinematics(p,a)[0]
    return 0.,(-2.3+2.3*math.cos(2*math.tau*p))*a

def neck_point(name,view):
    if view=='side':return RIGS[name]['neck'] if name in RIGS else SIDE_NECK
    return spec(name,view)[1][0]/2,154

def talking_source(name,view,phase_i,amount_i,mouth=None,head=(0,0),eyes=(0,False)):
    """Pose plus registered mouth and restrained head motion (V0.4.19)."""
    from cartoon.views.view_faces import apply_mouth,apply_head
    im=pose_source(name,view,phase_i,amount_i)[0];delta=head_delta(name,view,phase_i,amount_i)
    im=apply_mouth(im,name,view,mouth,delta)
    if eyes!=(0,False):
        from cartoon.views.view_eyes import apply_eyes
        im=apply_eyes(im,name,view,*eyes,delta)   # eyes: (lid, scared[, emotion])
    return apply_head(im,name,view,add(neck_point(name,view),delta),*head)

@lru_cache(maxsize=256)
def sprite(name,view,height,facing,phase_i,amount_i,mouth=None,head=(0,0),eyes=(0,False)):
    im=talking_source(name,view,phase_i,amount_i,mouth,head,eyes) if mouth is not None or head!=(0,0) or eyes!=(0,False) else pose_source(name,view,phase_i,amount_i)[0]
    w,h=spec(name,view)[1];scale=height/h
    im=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
    x=round((PAD+((RIGS[name]['anchor'] if name in RIGS else 89) if view=='side' else w/2))*scale);y=round((PAD+h)*scale)
    if view=='side' and facing=='left':im=ImageOps.mirror(im);x=im.width-x
    return im,x,y

# Approved data-only characters join last, after every table exists.
from cartoon.catalog.character_packs import load_approved
load_approved()
