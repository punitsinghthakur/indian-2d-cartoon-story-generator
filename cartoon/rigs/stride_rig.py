"""Measured independent two-bone walking rig on original modern cutouts.

Feet have separate, level stance layers; thighs, knees and wrists retain the
painted art. No runtime image generation. Neutral pose uses the original art.
"""
from cartoon.paths import PROJECT_ROOT
from pathlib import Path
from functools import lru_cache
import math,hashlib
import numpy as np
from PIL import Image,ImageDraw,ImageChops,ImageOps,ImageFilter
from cartoon.rigs.rigging import PAD,chain,rigid,solve,rot,sub,add,angle,alpha_connected_fraction,require_joint_attachment,compose_arm_depth
from cartoon.rigs.animation import smooth
from cartoon.rigs.shoulder_profiles import SHOULDERS

ASSETS=PROJECT_ROOT/'assets'
# Polygons and joints in original reviewed source pixels.
PROFILES={
 'char_teen_boy': {
 'file':'characters/family/char_teen_boy.png','size':(126,493),'neck':(54,99),'hip':(56,253),'stride':74,'lift':28,
 'legs':[
   dict(bones=((76,252),(75,355),(79,448)),poly=[(57,239),(96,239),(98,282),(94,335),(88,390),(88,440),(93,446),(108,451),(124,460),(125,475),(104,477),(57,474),(51,456),(51,428),(49,390),(51,348),(54,310)],foot_y=438),
   dict(bones=((39,249),(33,355),(34,454)),poly=[(29,239),(65,239),(65,280),(61,322),(55,350),(49,385),(46,420),(48,448),(49,450),(48,457),(61,469),(65,487),(43,492),(8,479),(6,462),(6,436),(9,400),(12,360),(16,324),(24,298),(25,274),(28,255)],foot_y=446)
 ],
 'arms':SHOULDERS['char_teen_boy']['arms'],
 },
 'char_father_modern': {
 'file':'characters/family/char_father_modern.png','size':(148,496),'neck':(74,91),'hip':(73,218),'stride':83,'lift':30,
 'legs':[
   dict(bones=((91,221),(87,359),(91,451)),poly=[(72,210),(117,210),(118,260),(116,309),(113,355),(111,401),(110,449),(121,458),(145,466),(147,477),(126,480),(73,476),(66,460),(67,411),(67,370),(70,326),(70,263)],foot_y=442),
   dict(bones=((55,221),(44,356),(45,461)),poly=[(40,209),(78,209),(84,239),(84,260),(79,308),(73,350),(66,395),(64,435),(62,451),(67,458),(69,466),(82,474),(90,489),(72,493),(25,488),(22,470),(22,442),(21,398),(23,356),(26,322),(30,280),(34,242),(40,209)],foot_y=451)
 ],
 'arms':SHOULDERS['char_father_modern']['arms'],
 },
}
ART_SHA256={'char_teen_boy': '45905ae02235fd8fb621b1fb71517ffd2ea3a70e87e729fed35cbe24e3338ee5', 'char_father_modern': '1e96eb387c61eaf7b28fba3734501bafb9ee42e32d96e0f9c4771a3aa7603e3f'}

@lru_cache(maxsize=2)
def source(name):
    p=PROFILES[name];path=ASSETS/p['file']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=ART_SHA256[name]:raise ValueError(f'{name}: stride source changed')
    with Image.open(path) as im:
        if im.size!=p['size']:raise ValueError('Stride rig source size changed')
        return im.convert('RGBA')

def polygon_mask(im,p):
    scale=3;mask=Image.new('L',(im.width*scale,im.height*scale));ImageDraw.Draw(mask).polygon([(x*scale,y*scale) for x,y in p],fill=255);return mask.resize(im.size,Image.Resampling.LANCZOS)

def mask_image(im,mask):
    out=im.copy();out.putalpha(ImageChops.multiply(im.getchannel('A'),mask));return out

@lru_cache(maxsize=2)
def layers(name):
    p=PROFILES[name];im=source(name);w,h=im.size
    # Retain the actual upper sleeve and skin down to the hand. Skin keying
    # only applies BELOW the cuff; it must never cut off the upper sleeve.
    ar=np.asarray(im,dtype=np.int16);r,g,b=ar[:,:,0],ar[:,:,1],ar[:,:,2]
    skin=Image.fromarray(np.uint8((r>g+13)&(g>b+12)&(r>75))*255).filter(ImageFilter.MaxFilter(5))
    arms=[];arm_masks=[]
    for a in p['arms']:
        full=polygon_mask(im,a['poly'])
        below=ImageChops.multiply(full,skin)
        top=Image.new('L',im.size)
        ImageDraw.Draw(top).rectangle((0,0,w,a['cuff']),fill=255)
        m=ImageChops.lighter(below,ImageChops.multiply(full,top))
        arms.append(mask_image(im,m));arm_masks.append(m)
    # The far sleeve was partly hidden in the still art: a narrow cut
    # from the torso can include chest-pocket pixels. Recover the hidden
    # sleeve using the matching near sleeve of this SAME original character,
    # tapered to the far shoulder and cuff. Keep its actual painted hand.
    far,near=p['arms'];F=far['bones'][0];N=near['bones'][0]
    fy,ny=far['cuff'],near['cuff']
    far_cuff_x=98 if name=='char_teen_boy' else 122
    near_cuff_x=21 if name=='char_teen_boy' else 27
    sx=.70 if name=='char_teen_boy' else .73
    sy=(fy-F[1])/(ny-N[1])
    far_slope=(far_cuff_x-F[0])/(fy-F[1]);near_slope=(near_cuff_x-N[0])/(ny-N[1])
    sleeve_mask=Image.new('L',im.size);ImageDraw.Draw(sleeve_mask).rectangle((0,0,w,ny+1),fill=255)
    sleeve=mask_image(arms[1],sleeve_mask)
    # Inverse affine source mapping: near -> tapered far sleeve.
    a=1/sx;b=-far_slope/sx+near_slope/sy
    c=N[0]-F[0]/sx-b*F[1]
    sleeve=sleeve.transform(im.size,Image.Transform.AFFINE,(a,b,c,0,1/sy,N[1]-F[1]/sy),Image.Resampling.BICUBIC)
    skin_mask=Image.new('L',im.size);ImageDraw.Draw(skin_mask).rectangle((0,fy-3,w,h),fill=255)
    forearm=mask_image(arms[0],skin_mask)
    forearm.alpha_composite(sleeve);arms[0]=forearm
    arm_union=ImageChops.lighter(*arm_masks)
    # The old still image includes the sleeve painted over the shirt. A cut
    # at the real shoulder exposes that area; rebuild only its measured
    # narrow torso strip from an uncontaminated nearby row of original fabric.
    profile=SHOULDERS[name]
    pixels=np.asarray(im).copy()
    out=pixels.copy()
    ma=np.asarray(arm_masks[0])>0;mb=np.asarray(arm_masks[1])>0
    for y in range(profile['torso_top'],profile['torso_bottom']+1):
        left=round(np.interp(y,[q[0] for q in profile['torso_left']],[q[1] for q in profile['torso_left']]))
        right=round(np.interp(y,[q[0] for q in profile['torso_right']],[q[1] for q in profile['torso_right']]))
        left=max(2,left);right=min(w-3,right)
        out[y,:left,3]=0;out[y,right+1:,3]=0
        for mask,lo,hi,step in ((mb,left,min(right,left+30),1),(ma,max(left,right-25),right,-1)):
            for x in range(lo,hi+1):
                if not mask[y,x] and pixels[y,x,3]>=200:continue
                # Search inward beyond the moving sleeve, and never copy
                # an exposed hand or transparent pixel.
                candidates=[]
                for sx in range(x+step,x+step*45,step):
                    if sx<left or sx>right:break
                    if not ma[y,sx] and not mb[y,sx] and pixels[y,sx,3]>=225:
                        candidates.append(sx)
                        if len(candidates)==4:break
                if not candidates:continue
                c=np.median(pixels[y,candidates,:3],axis=0)
                # A slight original-palette edge shading makes the newly
                # exposed side read as a shirt contour, not a flat cut edge.
                edge=min(x-left,right-x);c=c*(.72+.28*min(1.,edge/5))
                out[y,x,:3]=np.uint8(c);out[y,x,3]=254
    out[profile['torso_bottom']+1:,:,3]=0
    body=Image.fromarray(out,'RGBA')
    legs=[];feet=[]
    # The original hand hides a small trouser strip. Reconstruct only that
    # registered upper-thigh portion from the same texture row. Never sample
    # skin pixels or stretch the whole character into the newly exposed gap.
    hand_end=332 if name=='char_teen_boy' else 340
    contour=([(239,29,96),(260,29,96),(280,26,95),(300,21,93),(330,19,90)]
             if name=='char_teen_boy' else [(209,40,117),(240,37,116),(270,35,115),(300,30,113),(320,29,111),(340,27,109)])
    for i,l in enumerate(p['legs']):
        m=polygon_mask(im,l['poly'])
        clean=np.asarray(im).copy();ma=np.asarray(m).copy();aa=np.asarray(arm_union)>0
        for y in range(min(pt[1] for pt in l['poly']),hand_end):
            left=np.interp(y,[q[0] for q in contour],[q[1] for q in contour])
            right=np.interp(y,[q[0] for q in contour],[q[2] for q in contour])
            xs=np.arange(w)
            bound=np.clip(np.minimum(xs-left,right-xs)+.65,0.,1.)
            ma[y]=np.uint8(ma[y]*bound)
        m=Image.fromarray(ma,'L');ms=ma>0
        for y in range(min(pt[1] for pt in l['poly']),hand_end):
            sample=(78 if i==0 else 45) if name=='char_teen_boy' else (99 if i==0 else 59)
            sample=max(0,min(w-1,sample))
            # Source trousers at the interior thigh, not the occluding hand.
            sample_y=max(y,250 if name=='char_teen_boy' else 225)
            candidates=[x for x in range(max(0,sample-10),min(w,sample+11)) if clean[sample_y,x,3]>220 and not aa[sample_y,x]]
            if not candidates:continue
            color=np.median(clean[sample_y,candidates,:3],axis=0).astype(np.uint8)
            xs=np.arange(w)
            if name=='char_teen_boy':occluded=(xs>=93) if i==0 else (xs<=38)
            else:occluded=(xs>=111) if i==0 else (xs<=52)
            for x in np.flatnonzero(ms[y]&(occluded|aa[y]|(clean[y,:,3]<200)|(y<sample_y))):
                clean[y,x,:3]=color;clean[y,x,3]=254
        # No original hand outline may remain inside moving trouser artwork.
        repaired=Image.fromarray(clean,'RGBA')
        fy=l['foot_y']
        top=Image.new('L',im.size);ImageDraw.Draw(top).rectangle((0,0,w,fy+13),fill=255)
        bot=Image.new('L',im.size);ImageDraw.Draw(bot).rectangle((0,fy-3,w,h),fill=255)
        legs.append(mask_image(repaired,ImageChops.multiply(m,top)))
        feet.append(mask_image(repaired,ImageChops.multiply(m,bot)))
    # Form a fixed pelvis from the repaired pants texture. This overlaps
    # the moving thighs under the hem and hides their cut edges. The bottom
    # is tapered so it follows the shape without replacing the knee pose.
    pelvis=Image.new('RGBA',im.size)
    for leg in legs:pelvis.alpha_composite(leg)
    y0=profile['shirt_bottom']-3; y1=p['hip'][1]+28
    pelvis_poly=([(27,y0),(99,y0),(96,y1-13),(88,y1-5),(65,y1),(36,y1-5),(28,y1-13)]
                  if name=='char_teen_boy' else [(38,y0),(117,y0),(116,y1-13),(110,y1-4),(79,y1),(40,y1-5),(34,y1-13)])
    pm=polygon_mask(im,pelvis_poly)
    pm_ar=np.asarray(pm).copy()
    for y in range(y1-10,y1+1):
        pm_ar[y]=np.uint8(pm_ar[y]*(y1-y)/10)
    pelvis=mask_image(pelvis,Image.fromarray(pm_ar,'L'))
    return body,tuple(arms),tuple(legs),tuple(feet),pelvis

STANCE=.60
def foot_motion(phase,stride,lift):
    q=phase%1
    if q<STANCE:return stride*(.5-q/STANCE),0.,True
    v=(q-STANCE)/(1-STANCE)
    return stride*(-.5+smooth(v)),-lift*math.sin(math.pi*v),False

def kinematics(name,phase,amount):
    p=PROFILES[name];a=max(0.,min(1.,amount));stride=p['stride']
    # Hip drops slightly during contact and rises as the body passes over
    # the support foot. A small baseline bend keeps the leg within IK reach.
    bob=a*(7+2*math.cos(math.tau*2*phase))
    body_delta=(0,bob)
    legs=[];arms=[]
    for i,l in enumerate(p['legs']):
        root,knee,ankle=l['bones'];dx,dy,stance=foot_motion(phase+i*.5,stride,p['lift'])
        target=(ankle[0]+a*dx,ankle[1]+a*dy)
        pose=solve(l['bones'],add(root,body_delta),target,-1)
        legs.append((pose,target,stance))
    for i,arm in enumerate(p['arms']):
        root,elbow,wrist=arm['bones'];A=add(root,body_delta)
        # Shoulder drives the whole arm; opposite leg phase, slight lag,
        # natural elbow follow-through rather than a wrist-only wave.
        wave=math.cos(math.tau*(phase+i*.5-.035))
        upper=.46*wave*a
        lower=(-.075-.13*max(0.,-wave))*a
        B=add(A,rot(sub(elbow,root),upper));C=add(B,rot(sub(wrist,elbow),upper+lower))
        arms.append((A,B,C))
    return body_delta,tuple(legs),tuple(arms)

def depth_layers(name,phase_i,amount_i):
    """Return actual painted body, far and near layers for pixel-depth QA."""
    if not amount_i:raise ValueError('rest uses the original flat source image')
    p=PROFILES[name];im=source(name);w,h=im.size;size=(w+PAD*2,h+PAD*2)
    phase=phase_i/48;amount=amount_i/16
    body,arms,legs,feet,pelvis=layers(name)
    delta,legposes,armposes=kinematics(name,phase,amount)
    torso=rigid(body,size,(0,0),delta)
    out=Image.new('RGBA',size);min_overlap=1.;max_contact_error=0.
    for i,(dst,target,stance) in enumerate(legposes):
        spec=p['legs'][i];root,knee,ankle=dst
        leg=chain(legs[i],size,spec['bones'],dst,soft=19)
        # Keep the upper thigh tucked beneath the waistband, rather than
        # letting the rotated polygon stick out of the hip like a flap.
        yy,xx=np.ogrid[:size[1],:size[0]]
        sx=xx-PAD;sy=yy-PAD-delta[1];waist=SHOULDERS[name]['shirt_bottom']
        left,right=(27,99) if name=='char_teen_boy' else (38,117)
        extent=np.maximum(0,(sy-waist-15))*1.1
        edge=np.minimum(np.minimum(sy-(waist-4),sx-(left-extent)),(right+extent)-sx)
        mask=np.clip((edge+.55)/1.3,0,1)
        leg.putalpha(ImageChops.multiply(leg.getchannel('A'),Image.fromarray(np.uint8(mask*255),'L')))
        # Feet are not inherited from the shin angle. The sole is horizontal
        # in stance; a subtle tilt is only allowed during swing.
        turn=0 if stance else .10*math.sin(math.tau*(phase+i*.5))*amount
        foot=rigid(feet[i],size,spec['bones'][2],ankle,turn)
        min_overlap=min(min_overlap,require_joint_attachment(leg,foot,ankle,f'{name} ankle {i}',9,.14))
        max_contact_error=max(max_contact_error,math.hypot(ankle[0]-target[0],ankle[1]-target[1]) if stance else 0.)
        out.alpha_composite(leg);out.alpha_composite(foot)
    armlayers=[]
    for i,dst in enumerate(armposes):
        arm=chain(arms[i],size,p['arms'][i]['bones'],dst,soft=12)
        min_overlap=min(min_overlap,require_joint_attachment(torso,arm,dst[0],f'{name} true shoulder {i}',9,.14))
        # The actual painted sleeve, elbow and wrist must all exist in the
        # moving arm layer (not a numerical joint alone).
        alpha=np.asarray(arm.getchannel('A'))
        mid_upper=((dst[0][0]+dst[1][0])/2,(dst[0][1]+dst[1][1])/2)
        mid_lower=((dst[1][0]+dst[2][0])/2,(dst[1][1]+dst[2][1])/2)
        for label,joint in zip(('shoulder','upper_arm','elbow','forearm','wrist'),(dst[0],mid_upper,dst[1],mid_lower,dst[2])):
            x,y=round(joint[0]+PAD),round(joint[1]+PAD)
            patch=alpha[y-3:y+4,x-3:x+4]
            if patch.size!=49 or np.mean(patch>=128)<.55:
                raise ValueError(f'{name}: missing painted {label} {i}')
        armlayers.append(arm)
    out.alpha_composite(rigid(pelvis,size,(0,0),delta))
    out.alpha_composite(torso)
    return out,armlayers[0],armlayers[1],min_overlap,max_contact_error

@lru_cache(maxsize=192)
def pose_source(name,phase_i,amount_i):
    p=PROFILES[name];im=source(name);w,h=im.size;size=(w+PAD*2,h+PAD*2)
    if not amount_i:
        out=Image.new('RGBA',size);out.alpha_composite(im,(PAD,PAD));return out,1.,0.
    body,far,near,min_overlap,max_contact_error=depth_layers(name,phase_i,amount_i)
    out=compose_arm_depth(body,far,near)
    delta=kinematics(name,phase_i/48,amount_i/16)[0]
    conn=alpha_connected_fraction(out,add(p['neck'],delta))
    if conn<.997:raise ValueError(f'{name}: disconnected walking silhouette {conn:.4f}')
    if conn<1.:
        mask=out.getchannel('A').point(lambda p:255 if p>=128 else 0)
        seed=tuple(round(v+PAD) for v in add(p['neck'],delta))
        ImageDraw.floodfill(mask,seed,128,thresh=0)
        keep=mask.point(lambda p:255 if p==128 else 0).filter(ImageFilter.MaxFilter(5))
        out.putalpha(ImageChops.multiply(out.getchannel('A'),keep))
    return out,min_overlap,max_contact_error

@lru_cache(maxsize=192)
def sprite(name,height,facing,phase_i,amount_i):
    im,_,_=pose_source(name,phase_i,amount_i)
    w,h=PROFILES[name]['size'];s=height/h
    im=im.resize((round(im.width*s),round(im.height*s)),Image.Resampling.LANCZOS)
    ax=round((PAD+w/2)*s);ay=round((PAD+h)*s)
    if facing=='left':im=ImageOps.mirror(im);ax=im.width-ax
    return im,ax,ay
