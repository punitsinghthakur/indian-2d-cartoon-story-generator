"""V0.4.15 measured shoulder layers for original village walking cutouts.

The source artwork remains unchanged. Each shoulder/garment boundary is
registered in source pixels. The cutout is only used for unencumbered walk;
the original cuff/prop/posture system remains the fallback for held objects.
"""
from functools import lru_cache
import math
import numpy as np
from PIL import Image, ImageDraw, ImageChops, ImageFilter
from cartoon.rigs.rigging import PAD, add, sub, rot, chain, require_joint_attachment

# source-left = camera near; source-right = camera far.  The sleeve polygons
# overlap the existing exposed-arm mask at the cuff.  Torso bounds describe
# only the newly exposed shoulder-to-cuff region, not the full silhouette.
# Each row is (y, torso left, torso right).
PROFILES={
 'char_kid_boy':dict(
    near=(58,181),far=(134,180),swing=.34,
    near_poly=[(47,167),(65,165),(73,181),(71,200),(63,221),(60,236),(27,218),(24,211),(34,192)],
    far_poly=[(125,165),(143,174),(153,185),(163,208),(166,221),(151,230),(141,230),(139,211),(136,190)],
    edges=[(157,66,122),(165,62,132),(178,55,138),(205,68,143),(220,65,147),(237,61,147),(245,57,149),(270,53,148),(285,52,149),(305,48,151),(337,44,153)]),
 'char_kid_girl':dict(
    near=(69,173),far=(137,173),swing=.32,
    near_poly=[(59,157),(75,156),(84,174),(82,192),(73,219),(65,222),(38,211),(42,195),(50,177)],
    far_poly=[(128,157),(142,166),(151,180),(162,199),(162,211),(149,224),(139,224),(139,203),(135,183)],
    edges=[(157,63,132),(171,68,140),(195,77,142),(218,69,145),(233,65,145),(245,62,145),(265,61,146),(285,55,151),(305,48,157),(330,40,166)]),
 'char_father_village':dict(
    near=(48,138),far=(153,135),swing=.32,
    near_poly=[(35,126),(53,120),(64,139),(57,171),(49,205),(44,230),(39,240),(12,231),(5,222),(10,209),(18,181),(25,154)],
    far_poly=[(146,120),(165,137),(169,151),(183,197),(187,216),(195,225),(194,237),(170,245),(163,227),(162,201),(155,163)],
    edges=[(110,64,144),(120,53,153),(140,44,159),(170,55,163),(200,49,170),(224,47,174),(242,44,174),(250,43,175),(280,42,176),(310,42,177),(334,44,180)]),
 'char_grandmother':dict(
    near=(63,161),far=(166,165),swing=.27,
    near_poly=[(48,148),(70,140),(85,165),(78,186),(66,207),(57,231),(48,239),(18,225),(16,211),(26,181),(38,160)],
    far_poly=[(159,148),(177,165),(184,184),(186,210),(194,231),(177,238),(172,218),(168,190)],
    edges=[(143,55,167),(161,59,174),(182,75,181),(207,63,182),(230,54,182),(240,51,182),(245,49,182),(270,43,181),(300,36,181),(325,30,180),(349,27,181)],far_hidden=True),
 'char_vegetable_seller':dict(
    near=(140,164),far=(251,162),swing=.29,
    near_poly=[(127,146),(145,145),(160,159),(157,181),(148,204),(140,230),(130,251),(90,244),(86,231),(97,215),(106,191),(117,166)],
    far_poly=[(243,146),(258,156),(267,177),(275,203),(285,216),(302,237),(300,249),(280,260),(270,245),(268,217),(261,191)],
    edges=[(145,132,249),(165,137,260),(188,144,267),(215,141,275),(240,134,280),(254,130,281),(278,125,281),(302,123,283),(330,121,286),(352,119,289)],basket=True),
 'char_teacher_female':dict(
    near=(53,158),far=(143,158),swing=.30,
    near_poly=[(40,143),(60,137),(73,158),(66,182),(54,211),(45,220),(21,209),(13,205),(22,178),(29,160)],
    far_poly=[(131,142),(148,151),(153,172),(154,193),(157,208),(143,220),(137,215),(136,185)],
    edges=[(138,44,143),(156,48,149),(181,64,150),(207,53,150),(220,48,151),(234,47,152),(259,41,155),(284,35,157),(305,30,159),(343,26,160)],far_hidden=True),
}

def bones(name,side):
    from cartoon.rigs.village_rig import arm_joints
    p=PROFILES[name];old=arm_joints(name,side)
    return (p['near' if side=='left' else 'far'],old[1],old[2])

def pose(name,phase,amount,side):
    root,elbow,wrist=bones(name,side)
    wave=math.sin(math.tau*(phase+(.5 if side=='left' else 0)-.025))
    a=PROFILES[name]['swing']*wave*amount
    b=(-.035-.075*max(0.,-wave))*amount
    e=add(root,rot(sub(elbow,root),a));w=add(e,rot(sub(wrist,elbow),a+b))
    return root,e,w

def mask(im,pts):
    n=3;m=Image.new('L',(im.width*n,im.height*n))
    ImageDraw.Draw(m).polygon([(x*n,y*n) for x,y in pts],fill=255)
    return m.resize(im.size,Image.Resampling.LANCZOS)

def cut(im,m):
    out=im.copy();out.putalpha(ImageChops.multiply(im.getchannel('A'),m));return out

@lru_cache(maxsize=6)
def layers(name):
    from cartoon.rigs.village_rig import source,split_arm,arm_joints
    p=PROFILES[name];im=source(name);w,h=im.size
    body,far=split_arm(name);lb,near=split_arm(name,'left')
    lb=lb.copy();lb.putalpha(ImageChops.darker(body.getchannel('A'),lb.getchannel('A')))
    original=np.asarray(im);out=np.asarray(lb).copy()
    masks={side:mask(im,p[key+'_poly']) for side,key in [('left','near'),('right','far')]}
    # For the sari drape, retain the distinct gold draped border as part
    # of the torso. The camera-far hidden sleeve is reconstructed from the
    # same character's own near sleeve; no external art is used.
    sleeves={side:cut(im,m) for side,m in masks.items()}
    if p.get('far_hidden'):
        N=p['near'];F=p['far'];NC=arm_joints(name,'left')[0];FC=arm_joints(name,'right')[0]
        sx=.70;sy=(FC[1]-F[1])/(NC[1]-N[1])
        near_slope=(NC[0]-N[0])/(NC[1]-N[1]);far_slope=(FC[0]-F[0])/(FC[1]-F[1])
        a=1/sx;b=-far_slope/sx+near_slope/sy;c=N[0]-F[0]/sx-b*F[1]
        sleeves['right']=sleeves['left'].transform(im.size,Image.Transform.AFFINE,(a,b,c,0,1/sy,N[1]-F[1]/sy),Image.Resampling.BICUBIC)
    # Remove the narrow garment fringes captured by the old cuff polygons
    # using an original-skin key. Dilate by two source pixels to retain the
    # painted ink boundary and adjacent bracelets/watch.
    rgb=np.asarray(im,dtype=np.int16);r,g,b=rgb[:,:,0],rgb[:,:,1],rgb[:,:,2]
    skin=Image.fromarray(np.uint8((r>g+20)&(g>b+14)&(g>r*.53)&(r>100))*255).filter(ImageFilter.MaxFilter(5))
    arms={}
    for side,lower in [('left',near),('right',far)]:
        arm=sleeves[side].copy()
        cleaned=lower.copy()
        arm_skin=skin
        if name=='char_kid_girl':
            extra=Image.new('L',im.size);d=ImageDraw.Draw(extra)
            x0,x1=(8,53) if side=='left' else (151,182)
            d.rectangle((x0,273,x1,295),fill=255)
            arm_skin=ImageChops.lighter(arm_skin,extra)
        cleaned.putalpha(ImageChops.multiply(lower.getchannel('A'),arm_skin))
        arm.alpha_composite(cleaned);arms[side]=arm
    # Body has a measured garment envelope wherever the original arms
    # touch/occlude it. Rebuild only the newly exposed narrow side strips;
    # discard old sleeve/cuff/hand fragments outside the outline.
    am=np.asarray(masks['left'])>12;fm=np.asarray(masks['right'])>12
    la=np.asarray(near.getchannel('A'))>12;ra=np.asarray(far.getchannel('A'))>12
    left_art=am|la;right_art=fm|ra
    if p.get('far_hidden'):
        # Far sari sleeve is behind the gold sash. Keep the sash itself.
        right_art=ra
    skin_array=np.asarray(skin)
    cuff_top=max(arm_joints(name,side)[0][1] for side in ('left','right'))+7
    protect=np.zeros((h,w),dtype=bool)
    if name=='char_kid_girl':
        # The two braids/bows remain on the head, not on moving sleeves.
        hair=Image.new('L',im.size);d=ImageDraw.Draw(hair)
        d.polygon([(0,133),(52,134),(54,166),(37,189),(44,207),(30,235),(11,246),(0,244)],fill=255)
        d.polygon([(149,130),(190,142),(190,236),(181,246),(164,235),(158,219),(162,204),(153,191),(150,171)],fill=255)
        protect=np.asarray(hair)>0
    if p.get('basket'):
        basket=Image.new('L',im.size);d=ImageDraw.Draw(basket)
        d.polygon([(0,125),(114,125),(126,149),(112,179),(100,212),(107,239),(111,259),(84,268),(45,255),(20,230),(0,190)],fill=255)
        protect|=np.asarray(basket)>0
    for y in range(p['edges'][0][0],p['edges'][-1][0]+1):
        L=int(round(np.interp(y,[r[0] for r in p['edges']],[r[1] for r in p['edges']])))
        R=int(round(np.interp(y,[r[0] for r in p['edges']],[r[2] for r in p['edges']])))
        for x in range(w):
            if x<L or x>R:
                if protect[y,x]:
                    if not left_art[y,x] and not right_art[y,x]:
                        out[y,x]=original[y,x]
                    elif p.get('basket') and x<L and y<=264:
                        cand=[k for k in range(x-1,max(-1,x-48),-1) if protect[y,k] and not left_art[y,k] and original[y,k,3]>220]
                        if cand:out[y,x]=original[y,cand[0]]
                        else:out[y,x,3]=0
                    else:
                        # Preserve only true braid/ribbon pixels that were
                        # not covered by the source arm.
                        color=original[y,x,:3];dark=max(color)<120
                        pink=color[0]>120 and color[0]>color[1]*1.55 and color[2]>color[1]*1.05
                        if (dark or pink) and y<=225:out[y,x]=original[y,x]
                        else:out[y,x,3]=0
                else:out[y,x,3]=0
                continue
            # Do not repaint already visible sari drape, necklace or other
            # undamaged garment regions. Existing non-arm interior is sacred.
            if not (left_art[y,x] or right_art[y,x] or out[y,x,3]<190):continue
            if p.get('far_hidden') and x>(L+R)/2 and out[y,x,3]>210 and not (ra[y,x] and skin_array[y,x]>100):continue
            step=1 if x<(L+R)/2 else -1
            candidates=[k for k in range(x+step,R+1 if step>0 else L-1,step)
                        if not left_art[y,k] and not right_art[y,k] and original[y,k,3]>225
                        and max(original[y,k,:3])>80 and min(k-L,R-k)>=4]
            # The nearest pixel can be a dark ink contour; sample a few
            # pixels deeper in the same garment row and preserve its shade.
            if p.get('far_hidden'):
                # The draped gold stripe is a foreground decoration, not
                # the base color of the previously hidden outer sari.
                cloth=[k for k in candidates if (original[y,k,2]>=original[y,k,1]*.9 if name=='char_grandmother' else original[y,k,1]>original[y,k,0]*1.3)]
                if cloth:candidates=cloth
            if len(candidates)>6:candidates=candidates[2:7]
            if candidates:
                # Sample same-row adjacent garment, rather than introducing
                # another character's color or synthesizing a new outfit.
                rgb=np.median(original[y,candidates[:5],:3],axis=0).astype(float)
                edge=min(x-L,R-x);rgb*=.66+.34*min(1,edge/4)
                out[y,x,:3]=np.uint8(rgb);out[y,x,3]=255
            elif out[y,x,3]<190:
                # Narrow shoulder top may have no exposed neighboring pixels.
                # Retain original source pixel if present, otherwise no fill.
                out[y,x]=original[y,x] if original[y,x,3]>150 and max(original[y,x,:3])>60 else (0,0,0,0)
    return Image.fromarray(out,'RGBA'),arms

def walking_layers(name,phase,amount,mouth,blink,expression):
    from cartoon.rigs.village_rig import facial_patch
    from cartoon.rigs.village_gait import warp
    source,arms=layers(name)
    body,area=warp(facial_patch(source,name,mouth,blink,expression),name,phase,amount)
    moved={};overlap=1.
    for side in ('right','left'):
        dst=pose(name,phase,amount,side)
        im=chain(arms[side],body.size,bones(name,side),dst,soft=12)
        overlap=min(overlap,require_joint_attachment(body,im,dst[0],f'{name} {side} shoulder',radius=8,minimum=.12))
        alpha=np.asarray(im.getchannel('A'))
        for a in (dst[0],((dst[0][0]+dst[1][0])/2,(dst[0][1]+dst[1][1])/2),dst[1],((dst[1][0]+dst[2][0])/2,(dst[1][1]+dst[2][1])/2),dst[2]):
            x,y=round(a[0]+PAD),round(a[1]+PAD)
            if np.mean(alpha[y-3:y+4,x-3:x+4]>=128)<.55:
                raise ValueError(f'{name} {side}: missing painted arm around {a}')
        moved[side]=im
    return body,moved['right'],moved['left'],overlap,area,pose(name,phase,amount,'right')
