"""Measured independent two-bone walking rig on original modern cutouts.

Feet have separate, level stance layers; thighs, knees and wrists retain the
painted art. No runtime image generation. Neutral pose uses the original art.
"""
from pathlib import Path
from functools import lru_cache
import math,hashlib
import numpy as np
from PIL import Image,ImageDraw,ImageChops,ImageOps,ImageFilter
from rigging import PAD,chain,rigid,solve,rot,sub,add,angle,alpha_connected_fraction,require_joint_attachment
from animation import smooth

ASSETS=Path(__file__).parent/'assets'
# Polygons and joints in original reviewed source pixels.
PROFILES={
 'char_teen_boy': {
 'file':'characters/family/char_teen_boy.png','size':(126,493),'neck':(54,99),'hip':(56,253),'stride':74,'lift':28,
 'legs':[
   dict(bones=((76,252),(75,355),(79,448)),poly=[(57,239),(96,239),(98,282),(94,335),(88,390),(88,440),(93,446),(108,451),(124,460),(125,475),(104,477),(57,474),(51,456),(51,428),(49,390),(51,348),(54,310)],foot_y=438),
   dict(bones=((39,249),(33,355),(34,454)),poly=[(23,239),(68,239),(65,280),(61,322),(55,350),(49,385),(46,420),(48,448),(49,450),(48,457),(61,469),(65,487),(43,492),(8,479),(6,462),(6,436),(9,400),(12,360),(16,324),(24,298),(25,274)],foot_y=446)
 ],
 'arms':[
   dict(bones=((96,158),(100,216),(104,258)),poly=[(89,153),(104,151),(109,189),(110,219),(114,244),(119,264),(114,282),(104,286),(94,275),(93,258),(95,242),(91,220),(87,191)]),
   dict(bones=((22,163),(18,220),(23,265)),poly=[(10,157),(34,157),(32,190),(29,218),(31,242),(37,264),(38,279),(29,289),(18,286),(10,274),(8,250),(7,221),(8,191)])
 ],
 },
 'char_father_modern': {
 'file':'characters/family/char_father_modern.png','size':(148,496),'neck':(74,91),'hip':(73,218),'stride':83,'lift':30,
 'legs':[
   dict(bones=((91,221),(87,359),(91,451)),poly=[(72,210),(117,210),(118,260),(116,309),(113,355),(111,401),(110,449),(121,458),(145,466),(147,477),(126,480),(73,476),(66,460),(67,411),(67,370),(70,326),(70,263)],foot_y=442),
   dict(bones=((49,218),(44,356),(45,461)),poly=[(24,209),(91,209),(87,260),(82,308),(73,350),(66,395),(64,435),(62,451),(67,458),(69,466),(82,474),(90,489),(72,493),(25,488),(22,470),(22,442),(21,398),(23,356),(26,322),(29,280)],foot_y=451)
 ],
 'arms':[
   dict(bones=((119,206),(123,248),(128,274)),poly=[(109,198),(128,198),(130,228),(134,249),(139,269),(139,284),(133,299),(123,301),(115,294),(112,279),(114,264),(111,242),(109,219)]),
   dict(bones=((28,209),(30,254),(38,282)),poly=[(12,200),(43,201),(42,231),(45,252),(49,278),(52,296),(43,309),(31,309),(19,299),(14,282),(15,258),(12,233)])
 ],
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
    mask=Image.new('L',im.size);ImageDraw.Draw(mask).polygon(p,fill=255);return mask

def mask_image(im,mask):
    out=im.copy();out.putalpha(ImageChops.multiply(im.getchannel('A'),mask));return out

@lru_cache(maxsize=2)
def layers(name):
    p=PROFILES[name];im=source(name);w,h=im.size
    # Arms are exposed skin below the cuff; avoid taking pants along when
    # the original hand overlaps a trouser leg.
    ar=np.asarray(im,dtype=np.int16);r,g,b=ar[:,:,0],ar[:,:,1],ar[:,:,2]
    skin=Image.fromarray(np.uint8((r>g+13)&(g>b+12)&(r>75))*255).filter(ImageFilter.MaxFilter(5))
    arms=[];arm_masks=[]
    for a in p['arms']:
        m=ImageChops.multiply(polygon_mask(im,a['poly']),skin)
        # Cuff overlap: preserve the attached sleeve seam in both layers.
        y=a['bones'][0][1]
        full=polygon_mask(im,a['poly']);top=Image.new('L',im.size);ImageDraw.Draw(top).rectangle((0,0,w,y+5),fill=255)
        m=ImageChops.lighter(m,ImageChops.multiply(full,top))
        arms.append(mask_image(im,m));arm_masks.append(m)
    arm_union=ImageChops.lighter(*arm_masks)
    # Upper-body layer ends immediately below the hips. Remove hands and
    # forearms below the cuff, but keep the parent overlap.
    body_mask=Image.new('L',im.size);ImageDraw.Draw(body_mask).rectangle((0,0,w,(244 if name=='char_teen_boy' else p['hip'][1]+5)),fill=255)
    for a,m in zip(p['arms'],arm_masks):
        erase=Image.new('L',im.size);ImageDraw.Draw(erase).rectangle((0,a['bones'][0][1]+7,w,h),fill=255)
        body_mask=ImageChops.subtract(body_mask,ImageChops.multiply(m,erase))
    if name=='char_teen_boy':
        # Trim the original painted arm edge from the shirt side only below
        # the stable cuff overlap. Otherwise a narrow stray skin stroke
        # becomes visible when the arm swings forward.
        draw=ImageDraw.Draw(body_mask)
        draw.rectangle((0,180,27,243),fill=0)
        draw.rectangle((96,174,w,243),fill=0)
    body=mask_image(im,body_mask)
    legs=[];feet=[]
    # The original hand hides a small trouser strip. Reconstruct only that
    # registered upper-thigh portion from the same texture row. Never sample
    # skin pixels or stretch the whole character into the newly exposed gap.
    hand_end=302 if name=='char_teen_boy' else 310
    for i,l in enumerate(p['legs']):
        m=polygon_mask(im,l['poly'])
        clean=np.asarray(im).copy();ms=np.asarray(m)>0;aa=np.asarray(arm_union)>0
        for y in range(p['hip'][1]-6,hand_end):
            sample=(78 if i==0 else 45) if name=='char_teen_boy' else (99 if i==0 else 59)
            sample=max(0,min(w-1,sample))
            # Source trousers at the interior thigh, not the occluding hand.
            candidates=[x for x in range(max(0,sample-10),min(w,sample+11)) if clean[y,x,3]>220 and not aa[y,x]]
            if not candidates:continue
            color=np.median(clean[max(y,250) if name=='char_teen_boy' else y,candidates,:3],axis=0).astype(np.uint8)
            xs=np.arange(w)
            if name=='char_teen_boy':occluded=(xs>=93) if i==0 else (xs<=38)
            else:occluded=(xs>=111) if i==0 else (xs<=52)
            for x in np.flatnonzero(ms[y]&(occluded|aa[y]|(clean[y,:,3]<200))):
                clean[y,x,:3]=color;clean[y,x,3]=254
        # No original hand outline may remain inside moving trouser artwork.
        repaired=Image.fromarray(clean,'RGBA')
        fy=l['foot_y']
        top=Image.new('L',im.size);ImageDraw.Draw(top).rectangle((0,0,w,fy+13),fill=255)
        bot=Image.new('L',im.size);ImageDraw.Draw(bot).rectangle((0,fy-3,w,h),fill=255)
        legs.append(mask_image(repaired,ImageChops.multiply(m,top)))
        feet.append(mask_image(repaired,ImageChops.multiply(m,bot)))
    return body,tuple(arms),tuple(legs),tuple(feet)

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
        swing=-math.sin(math.tau*(phase+i*.5))*a
        # The arms counter the corresponding leg, with a soft elbow flex.
        upper=.31*swing;lower=.16*swing-.07*a
        B=add(A,rot(sub(elbow,root),upper));C=add(B,rot(sub(wrist,elbow),upper+lower))
        arms.append((A,B,C))
    return body_delta,tuple(legs),tuple(arms)

@lru_cache(maxsize=192)
def pose_source(name,phase_i,amount_i):
    p=PROFILES[name];im=source(name);w,h=im.size;size=(w+PAD*2,h+PAD*2)
    phase=phase_i/48;amount=amount_i/16
    if not amount:
        out=Image.new('RGBA',size);out.alpha_composite(im,(PAD,PAD));return out,1.,0.
    body,arms,legs,feet=layers(name)
    delta,legposes,armposes=kinematics(name,phase,amount)
    torso=rigid(body,size,(0,0),delta)
    out=Image.new('RGBA',size);min_overlap=1.;max_contact_error=0.
    for i,(dst,target,stance) in enumerate(legposes):
        spec=p['legs'][i];root,knee,ankle=dst
        leg=chain(legs[i],size,spec['bones'],dst,soft=19)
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
        min_overlap=min(min_overlap,require_joint_attachment(torso,arm,dst[0],f'{name} arm {i}',8,.14))
        armlayers.append(arm)
    out.alpha_composite(armlayers[0]);out.alpha_composite(torso);out.alpha_composite(armlayers[1])
    conn=alpha_connected_fraction(out,add(p['neck'],delta))
    if conn<.99:raise ValueError(f'{name}: disconnected walking silhouette {conn:.4f}')
    return out,min_overlap,max_contact_error

@lru_cache(maxsize=192)
def sprite(name,height,facing,phase_i,amount_i):
    im,_,_=pose_source(name,phase_i,amount_i)
    w,h=PROFILES[name]['size'];s=height/h
    im=im.resize((round(im.width*s),round(im.height*s)),Image.Resampling.LANCZOS)
    ax=round((PAD+w/2)*s);ay=round((PAD+h)*s)
    if facing=='left':im=ImageOps.mirror(im);ax=im.width-ax
    return im,ax,ay
