"""Source-specific painted-profile walking for the additional village cast.

Split skirts/saris retain the actual garment silhouette; their concealed knees
are not invented. Their visible ankles/shoes move independently. Dhoti and
short exposed legs use separate articulated segments. All camera-far limbs
are composited behind the torso. No cross-character borrowed art.
"""
import math
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from cartoon.rigs.rigging import PAD,add,sub,length,rot,chain,rigid,solve,compose_arm_depth,joint_overlap
from cartoon.rigs.stride_rig import foot_motion

# hip, knee, ankle, body hem, shoe cut, stride, lift, shoulder, elbow,
# wrist, polygon of visible arm, neck, body anchor. Positions in native pixels.
RIGS={
 'char_kid_girl':dict(leg=((65,394),(61,417),(65,440)),hem=400,shoe=435,stride=32,lift=10,arm=((74,171),(76,239),(81,275)),poly=[(65,154),(83,154),(93,169),(94,207),(90,223),(89,258),(96,276),(100,294),(94,313),(82,320),(68,315),(64,297),(65,270),(60,239),(58,207),(58,183)],neck=(83,145),anchor=76,near=[(48,389),(89,389),(85,429),(127,431),(135,463),(37,465),(42,427)],depth=(254,433,13,4)),
 'char_father_village':dict(leg=((61,340),(59,403),(65,465)),hem=343,shoe=459,stride=51,lift=15,arm=((45,147),(47,231),(52,289)),poly=[(36,132),(53,132),(65,145),(68,212),(64,236),(61,268),(70,285),(76,306),(72,325),(63,334),(49,332),(42,320),(41,292),(34,266),(29,235),(23,210),(24,164)],neck=(60,131),anchor=62,near=[(42,331),(94,331),(95,369),(83,420),(74,440),(76,456),(119,461),(119,495),(29,495),(29,455),(35,427),(24,382)],depth=(338,463,23,8)),
 'char_grandmother':dict(leg=None,hem=479,shoe=475,stride=24,lift=6,arm=((80,171),(79,240),(84,286)),poly=[(68,149),(89,150),(99,167),(100,213),(93,243),(92,274),(102,297),(100,322),(89,343),(75,343),(68,333),(61,310),(61,289),(56,262),(53,224),(54,185)],neck=(104,137),anchor=95,near=[(36,470),(117,470),(119,503),(30,503)],depth=(318,480,8,3)),
 'char_vegetable_seller':dict(leg=((117,341),(121,403),(122,468)),hem=348,shoe=461,stride=50,lift=15,arm=((126,172),(126,233),(136,291)),poly=[(113,146),(136,144),(148,160),(157,185),(152,221),(144,235),(145,271),(155,293),(160,319),(150,340),(135,345),(117,337),(117,309),(109,281),(108,238),(101,225),(103,190)],neck=(158,143),anchor=135,near=[(96,335),(179,335),(179,385),(144,427),(139,454),(183,455),(188,511),(84,511),(89,456),(91,432),(85,392)],depth=(348,475,23,8)),
 'char_teacher_female':dict(leg=None,hem=479,shoe=474,stride=24,lift=6,arm=((65,156),(68,225),(75,278)),poly=[(53,134),(72,134),(84,148),(84,188),(80,211),(78,250),(88,279),(87,307),(80,329),(69,330),(59,320),(57,298),(52,268),(49,233),(46,198),(45,168)],neck=(86,121),anchor=75,near=[(34,470),(113,470),(115,505),(30,505)],depth=(310,479,8,3)),
}

def poly_mask(im,points):
    m=Image.new('L',im.size);ImageDraw.Draw(m).polygon(points,fill=255);return m

@lru_cache(maxsize=8)
def layers(name):
    from cartoon.views.character_views import source,_cut,_band
    cfg=RIGS[name];im=source(name,'side');w,h=im.size
    # Isolate the painted sleeve but only skin/bracelet/outline below it:
    # avoid moving rectangular patches of adjacent skirt/kurta.
    mask=poly_mask(im,cfg['poly'])
    aa=np.array(im).astype(int);r,g,b=aa[:,:,:3].transpose(2,0,1)
    cuffs={'char_kid_girl':213,'char_father_village':239,'char_grandmother':222,'char_vegetable_seller':239,'char_teacher_female':194}
    skin=(r>105)&(r>g+13)&(g>b+12)&(b<180)&(aa[:,:,3]>30)
    gold=(r>150)&(g>105)&(r>g+20)&(g>b+45)&(b<95)
    if name=='char_kid_girl':skin[235:258]&=~gold[235:258]
    if name=='char_teacher_female':skin[220:]&=~gold[220:]
    if name=='char_grandmother':skin[300:]&=~gold[300:]
    outline=Image.fromarray(np.uint8(skin*255),'L').filter(ImageFilter.MaxFilter(7))
    broad=np.asarray(mask.filter(ImageFilter.MaxFilter(5 if name!="char_kid_girl" else 9)))>0
    new=np.array(mask);cut=cfg.get('cuff',cuffs.get(name));new[cut:]=np.where(broad[cut:],np.asarray(outline)[cut:],0)
    if name=='char_teacher_female':
        # The diagonal sari border is beside the fingertips, never on skin.
        for y in range(270,min(335,h)):
            limit=np.interp(y,[270,290,310,320,330,335],[85,88,86,82,76,70])
            new[y,int(limit)+1:]=0
    mask=Image.fromarray(new,'L');arm=_cut(im,mask)
    # Repair covered cloth using samples from the same row of the painted
    # source. Do not alter alpha, rear braids, basket or background.
    a=np.array(im);b=a.copy();m=np.array(mask.filter(ImageFilter.MaxFilter(5)))>0
    # Sample cloth beside the arm on every row, ignoring ink lines, then take a
    # running median down the garment: one dark outline can no longer become a
    # horizontal stripe behind the swinging arm.
    top=max(0,min(p[1] for p in cfg['poly']));bottom=min(h-1,max(p[1] for p in cfg['poly'])+8);samples={}
    for y in range(top,bottom):
        row=a[y].astype(int);r,g,bl=row[:,:3].T
        skin=(r>145)&(r>g+20)&(g>bl+20)&(bl<175)
        valid=np.flatnonzero((row[:,3]>180)&(~m[y])&(~skin))
        affected=np.flatnonzero(m[y]&(row[:,3]>0))
        if not len(valid) or not len(affected):continue
        bright=row[valid,:3].max(1);valid=valid[bright>=.72*np.median(bright)]
        left=valid[valid<affected[0]];right=valid[valid>affected[-1]]
        # Prefer forward cloth over the braid or the basket when possible.
        lc=np.median(row[left[-7:],:3],axis=0) if len(left) else np.median(row[valid[:7],:3],axis=0)
        rc=np.median(row[right[:8],:3],axis=0) if len(right) else lc
        if name in ('char_kid_girl','char_vegetable_seller','char_father_village'):lc=rc
        samples[y]=(affected,lc,rc)
    keys=np.array(sorted(samples))
    for y in keys:
        near_rows=keys[np.abs(keys-y)<=9];affected=samples[y][0]
        lc=np.median([samples[k][1] for k in near_rows],axis=0);rc=np.median([samples[k][2] for k in near_rows],axis=0)
        for x in affected:
            f=(x-affected[0])/max(1,affected[-1]-affected[0])
            color=(1-f)*lc+f*rc
            if name=='char_kid_girl' and 241<=y<=254:color=np.array([220,174,57])
            elif name in ('char_teacher_female','char_grandmother'):
                knots=([(245,109,116),(280,97,107),(300,86,100),(320,79,90),(330,73,84),(340,61,78),(360,43,62),(375,30,47)] if name=='char_teacher_female' else [(270,138,147),(300,126,138),(330,110,125),(345,99,115),(360,86,105),(375,70,91),(390,51,73)])
                if knots[0][0]<=y<=knots[-1][0]:
                    lo=np.interp(y,[k[0] for k in knots],[k[1] for k in knots]);hi=np.interp(y,[k[0] for k in knots],[k[2] for k in knots])
                    if lo<=x<=hi:color=np.array([224,169,46])*(.63 if min(x-lo,hi-x)<1.1 else 1.)
            b[y,x,:3]=color
    repaired=Image.fromarray(b,'RGBA')
    body=_band(repaired,0,cfg['hem'])
    # Preserve the painted hem including original antialiasing and allow
    # a small attachment overlap hidden behind it.
    near=_cut(im,poly_mask(im,cfg['near']))
    leg=_band(near,cfg['hem']-11,cfg['shoe']+5) if cfg['leg'] else None
    foot=_band(near,cfg['shoe']-7,h-1)
    return body,arm,leg,foot

def kinematics(name,phase,amount):
    c=RIGS[name]; bones=c['leg'];poses=[];arms=[]
    targets=[]
    for i in range(2):
        q=(phase+i*.5)%1
        dx,dy,stance=foot_motion(q,c['stride'],c['lift'])
        targets.append((dx*amount,dy*amount-(2*amount if i==0 else 0),stance))
    drop=0.
    if bones:
        reach=length(sub(bones[1],bones[0]))+length(sub(bones[2],bones[1]))-.6*amount
        for dx,dy,_ in targets:
            drop=max(drop,bones[2][1]+dy-bones[0][1]-math.sqrt(max(1.,reach**2-(bones[2][0]+dx-bones[0][0])**2)))
    # The long skirt hides knee bends; a small vertical oscillation is enough.
    delta=(0.,drop if bones else 1.2*amount*(1-math.cos(2*math.tau*phase)))
    for i,(dx,dy,stance) in enumerate(targets):
        if bones:
            target=add(bones[2],(dx,dy)); pose=solve(bones,add(bones[0],delta),target,-1)
        else:
            target=(c['anchor']+dx, c['shoe']+dy);pose=None
        poses.append((pose,target,stance))
        q=(phase+i*.5)%1;wave=math.cos(math.tau*(q-.04));b=c['arm']
        root=add(b[0],delta);upper=.19*wave*amount;lower=-.065*max(0.,-wave)*amount
        elbow=add(root,rot(sub(b[1],b[0]),upper));wrist=add(elbow,rot(sub(b[2],b[1]),upper+lower))
        arms.append((root,elbow,wrist))
    return delta,poses,arms

def side_pose_layers(name,phase,amount):
    from cartoon.views.character_views import source,_shade
    c=RIGS[name];im=source(name,'side');size=(im.width+2*PAD,im.height+2*PAD)
    body,arm,leg,foot=layers(name);delta,poses,arms=kinematics(name,phase,amount)
    out=Image.new('RGBA',size);err=0.;overlaps=[]
    for i,(pose,target,stance) in enumerate(poses):
        srcfoot=_shade(foot,.84) if i==0 else foot
        if c['leg']:
            srcleg=_shade(leg,.84) if i==0 else leg
            moved_leg=chain(srcleg,size,c['leg'],pose,soft=10)
            shoe=rigid(srcfoot,size,c['leg'][2],pose[2],0 if stance else -.08*math.sin(math.tau*(phase+i*.5))*amount)
            overlaps.append(joint_overlap(moved_leg,shoe,pose[2],radius=9))
            out.alpha_composite(moved_leg);out.alpha_composite(shoe)
            if stance:err=max(err,length(sub(pose[2],target)))
        else:
            # Only visible shoe/ankle, not a fabricated leg through the sari.
            out.alpha_composite(rigid(srcfoot,size,(c['anchor'],c['shoe']),target))
    out.alpha_composite(rigid(body,size,(0,0),delta))
    far=chain(_shade(arm,.83),size,c['arm'],arms[0],soft=12)
    near=chain(arm,size,c['arm'],arms[1],soft=12)
    overlaps.extend(joint_overlap(out,layer,pose[0],radius=9) for layer,pose in zip((far,near),arms))
    return out,far,near,min(overlaps),err,add(c['neck'],delta)

def side_pose(name,phase,amount):
    body,far,near,quality,error,neck=side_pose_layers(name,phase,amount)
    return compose_arm_depth(body,far,near),quality,error,neck
