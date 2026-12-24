"""Offline, conservative character-pack artwork preparation and fitting.

Scores are similarity measures, not model confidence or proof of correct rigging.
A human must inspect the generated overlays and motion previews before approval.
"""
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from cartoon.catalog import character_packs as packs
from cartoon.views import character_views as cv
from cartoon.views.prepare_turnaround import prepare


def fingerprint(im):
    """Compare silhouette at fixed relative height, retaining body aspect."""
    a=np.asarray(im.getchannel('A').resize((96,96),Image.Resampling.BILINEAR))>64
    # Width, relative centre and occupancy describe head, torso, arms and hem.
    rows=[]
    for row in np.array_split(a,12):
        xx=np.flatnonzero(row.any(axis=0))
        rows.extend((row.mean(), (xx[-1]-xx[0])/96 if xx.size else 0,
                     (xx[-1]+xx[0])/192 if xx.size else .5))
    return np.array([im.width/im.height,*rows])


def art_path(profile, view):
    return next(p for p in (cv.ASSETS/profile[view][0],packs.ROOT/profile[view][0]) if p.is_file())


def rank_templates(images, profiles):
    target={v:fingerprint(images[v]) for v in packs.VIEWS}
    ranked=[]
    for name, profile in profiles.items():
        try:
            distances=[]
            for v in packs.VIEWS:
                with Image.open(art_path(profile,v)) as im:
                    d=np.abs(target[v]-fingerprint(im))
                distances.append(float(.45*d[0]+.55*d[1:].mean()))
            ranked.append({'template':name,'distance':round(sum(distances)/3,6)})
        except (StopIteration,OSError):
            continue
    return sorted(ranked,key=lambda x:(x['distance'],x['template']))


def prepare_input(source, dest, height, splits, facing, find_splits):
    """Normalize input without ever changing the caller's source artwork."""
    source=Path(source)
    if source.is_dir():
        if splits:raise ValueError('--splits applies only to a sheet')
        for v in packs.VIEWS:
            with Image.open(source/f'{v}.png') as im:
                if im.mode!='RGBA' or im.getchannel('A').getextrema()[0]!=0:
                    raise ValueError(f'{v}: use transparent RGBA PNG')
                box=im.getchannel('A').point(lambda x:255 if x>=16 else 0).getbbox()
                if not box:raise ValueError(f'{v}: empty image')
                im=im.crop(box)
                im.resize((round(im.width*height/im.height),height),Image.Resampling.LANCZOS).save(dest/f'{v}.png')
    else:
        prepare(source,dest,height,False,splits or find_splits(source))
    if facing=='left':
        path=dest/'side.png'
        with Image.open(path) as im:flipped=ImageOps.mirror(im)
        flipped.save(path)
    result={}
    for v in packs.VIEWS:
        path=dest/f'{v}.png'
        with Image.open(path) as im:
            if im.width<32 or im.width>height*1.35:raise ValueError(f'{v}: not a supported upright body proportion')
            result[v]={'size':im.size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    if len({r['sha256'] for r in result.values()})!=3:
        raise ValueError('Front, side and back must be three distinct views')
    return result


def _feature(im):
    a=np.asarray(im.convert('L'),dtype=np.float32)/255
    # Local edge signal makes matching less sensitive to clothes/skin colour.
    gy,gx=np.gradient(a)
    return np.hypot(gx,gy)


def _offset(ref, target, center, radius, search):
    """Match a small source patch, only shift if match is strong and improves."""
    x,y=map(round,center);rx,ry=map(lambda n:max(3,round(n)),radius)
    h,w=target.shape
    if x-rx-search<0 or y-ry-search<0 or x+rx+search>=w or y+ry+search>=h:
        return 0,0,0.0
    patch=ref[y-ry:y+ry+1,x-rx:x+rx+1];p=patch-patch.mean();norm=np.linalg.norm(p)
    if norm<.05:return 0,0,0.0
    def score(dx,dy):
        q=target[y+dy-ry:y+dy+ry+1,x+dx-rx:x+dx+rx+1];q=q-q.mean()
        return float(np.sum(p*q)/(norm*np.linalg.norm(q)+1e-8))
    base=score(0,0)
    if base>.92:return 0,0,round(base,3)
    candidates=[(score(dx,dy),dx,dy) for dy in range(-search,search+1) for dx in range(-search,search+1)]
    value,dx,dy=max(candidates,key=lambda r:(r[0],-abs(r[1])-abs(r[2])))
    if value<.58 or value-base<.12:return 0,0,round(base,3)
    return dx,dy,round(value,3)


def eye_white_mask(a):
    # Near-white neutral pixels tolerate minor resampling of tiny painted eyes.
    rgb=a[...,:3].astype(np.int16)
    return (rgb.min(2)>202)&(rgb.max(2)-rgb.min(2)<40)&(a[...,3]>16)


def _eye_white_offset(im,e,dx,dy):
    """Compensate for resampling of small painted eyes, with a tiny search."""
    a=np.asarray(im);white=eye_white_mask(a)
    Y,X=np.mgrid[:a.shape[0],:a.shape[1]]+.5
    def fraction(x,y):
        m=((X-e[0]-x)/e[2])**2+((Y-e[1]-y)/e[3])**2<=1
        return float((white&m).sum()/max(1,m.sum()))
    base=fraction(dx,dy)
    if base>=.14:return dx,dy
    # Do not chase a white object elsewhere on the face.
    options=[(fraction(dx+x,dy+y),x,y) for x in range(-2,3) for y in range(-2,3)]
    score,x,y=max(options,key=lambda r:(r[0],-abs(r[1])-abs(r[2])))
    return (dx+x,dy+y) if score>=.14 and score-base>=.015 else (dx,dy)


def refine_face(pack, images, profile):
    """Bounded local registration of eyes/brows and mouth; never invent art."""
    fits=[]
    for v in ('front','side'):
        im=images[v]
        with Image.open(art_path(profile,v)) as ref:
            ref=_feature(ref.resize(im.size,Image.Resampling.LANCZOS))
        target=_feature(im);search=max(3,min(12,round(im.height*.018)))
        for i,(e,b) in enumerate(pack['eyes'][v]):
            dx,dy,score=_offset(ref,target,e[:2],(e[2]*1.6,e[3]*1.6),search)
            dx,dy=_eye_white_offset(im,e,dx,dy)
            e[0]+=dx;e[1]+=dy
            b[:]=[b[0]+dx,b[1]+dy,b[2]+dx,b[3]+dy]
            fits.append({'view':v,'part':f'eye_{i+1}','offset':[dx,dy],'similarity':score})
        face=pack['face'][v]
        if v=='front':c=face['c'];radius=(max(7,face['w']*.9),max(5,face['h']*1.4))
        else:
            a,b=face['corner'],face['closed'];c=((a[0]+b[0])/2,(a[1]+b[1])/2)
            radius=(max(5,abs(a[0]-b[0])*.6),max(5,abs(a[1]-b[1])+3))
        dx,dy,score=_offset(ref,target,c,radius,search)
        for k in ('c','corner','upper','closed','open'):
            if k in face:face[k][0]+=dx;face[k][1]+=dy
        for k in ('erase','stache'):
            if k in face and face[k] is not None:face[k]=[[p[0]+dx,p[1]+dy] for p in face[k]]
        face['box']=[face['box'][0]+dx,face['box'][1]+dy,face['box'][2]+dx,face['box'][3]+dy]
        fits.append({'view':v,'part':'mouth','offset':[dx,dy],'similarity':score})
    return fits
