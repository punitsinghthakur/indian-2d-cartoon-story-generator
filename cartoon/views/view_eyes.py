"""Blinking and a scared expression for the painted turnaround faces (V0.4.20).

Eyes and brows are measured per source view (front: two, side: one). Eyelids
use skin of the same sprite. Unchanged pixels stay identical to the artwork.
"""
from functools import lru_cache
import math
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from cartoon.rigs.village_gait import smooth

LIDS=3                                             # 0 open .. 3 closed
INK=(43,17,10,255)
# eye: centre x/y, radius x/y. brow: box. Native source pixels.
EYES={
 'char_kid_boy':{'front':[((75,101.5,12.5,13.5),(57,66,88,86)),((126,101.5,12.5,13.5),(113,64,144,84))],'side':[((134.5,97,8.5,14),(121,59,146,81))]},
 'char_kid_girl':{'front':[((70,89,12.5,13.5),(53,56,83,76)),((119.5,88.5,12.5,13.5),(107,55,136,74))],'side':[((123,89,9,13.5),(109,55,135,75))]},
 'char_father_village':{'front':[((88,61.5,9,8.5),(74,38,97,54)),((118.5,61.5,8.5,8.5),(109,38,132,53))],'side':[((87,60,6.5,8.5),(74,37,95,53))]},
 'char_grandmother':{'front':[((101,76,12,10.5),(84,45,112,61)),((147,76,12,10.5),(136,45,163,61))],'side':[((139.5,76.5,7,11),(123,43,144,61))]},
 'char_vegetable_seller':{'front':[((111.5,70,10,8.5),(97,45,122,63)),((148,70,10,8.5),(137,45,162,62))],'side':[((183.5,71.5,7.5,9.5),(170,46,192,63))]},
 'char_teacher_female':{'front':[((74,70.5,10.5,10),(58,46,83,60)),((112,70.5,10.5,10),(101,46,126,59))],'side':[((106.5,66,8,10),(96,41,117,56))]},
}

def diffuse(a,hole,known,rounds=140):
    """Fill hole from known neighbouring skin only."""
    if known.sum()<8:raise ValueError('no registered skin beside facial feature')
    mean=a[known][:,:3].mean(0);fill=np.where(known[...,None],a[...,:3],mean)
    for _ in range(rounds):
        p=np.pad(fill,((1,1),(1,1),(0,0)),'edge');average=(p[:-2,1:-1]+p[2:,1:-1]+p[1:-1,:-2]+p[1:-1,2:])/4
        fill=np.where(known[...,None],a[...,:3],average)
    return fill

def _box(eye,brow,size):
    cx,cy,rx,ry=eye;return (max(0,math.floor(min(cx-rx,brow[0])-6)),max(0,math.floor(brow[1]-9)),min(size[0],math.ceil(max(cx+rx,brow[2])+6)),min(size[1],math.ceil(cy+ry+5)))

@lru_cache(maxsize=24)
def _parts(name,view,index):
    from cartoon.views.character_views import source
    eye,brow=EYES[name][view][index];im=source(name,view);box=_box(eye,brow,im.size);x0,y0,x1,y1=box
    a=np.array(im.crop(box)).astype(float);r,g,b,al=a.transpose(2,0,1);skin=(al>240)&(r>195)&(r-b>70)&(g>105)&(g<205)
    Y,X=np.mgrid[y0:y1,x0:x1]+.5;cx,cy,rx,ry=eye
    eyehole=((X-cx)/(rx+1.6))**2+((Y-cy)/(ry+1.6))**2<=1
    inside=(X>brow[0])&(X<brow[2])&(Y>brow[1])&(Y<brow[3]);dark=inside&~skin&(al>200)
    browhole=np.asarray(Image.fromarray(np.uint8(dark*255)).filter(ImageFilter.MaxFilter(3)))>0
    eyefill=diffuse(a,eyehole,skin&~eyehole&~browhole);browfill=diffuse(a,browhole,skin&~browhole&~eyehole)
    # Brow cutout with soft alpha from its contrast against repaired skin.
    contrast=np.abs(a[...,:3]-browfill).max(2);cut=a.copy();cut[...,3]=np.where(browhole,np.clip((contrast-10)*3.2,0,255),0)
    return box,a,eyehole,eyefill,browhole,browfill,cut

def _components(mask):
    """8-connected labels of a small boolean mask."""
    lab=np.zeros(mask.shape,int);k=0
    for y,x in zip(*np.nonzero(mask)):
        if lab[y,x]:continue
        k+=1;stack=[(y,x)];lab[y,x]=k
        while stack:
            cy,cx=stack.pop()
            for ny in range(max(0,cy-1),min(mask.shape[0],cy+2)):
                for nx in range(max(0,cx-1),min(mask.shape[1],cx+2)):
                    if mask[ny,nx] and not lab[ny,nx]:lab[ny,nx]=k;stack.append((ny,nx))
    return lab,k

@lru_cache(maxsize=24)
def brow_mask(name,view,index):
    """V0.5.9: the brow alone. Hair that reaches into the brow box joins the
    brow only through a thin neck: shrinking the mask by a pixel separates
    them, the largest piece is the brow, and growing it back restores its
    soft edge."""
    browhole=_parts(name,view,index)[4]
    core=np.asarray(Image.fromarray(np.uint8(browhole*255)).filter(ImageFilter.MinFilter(3)))>0
    lab,k=_components(core)
    if not k:return browhole
    biggest=1+int(np.argmax([(lab==j).sum() for j in range(1,k+1)]))
    grown=np.asarray(Image.fromarray(np.uint8((lab==biggest)*255)).filter(ImageFilter.MaxFilter(5)))>0
    return browhole&grown

def _brow_only(browhole,cut,keep):
    cut=cut.copy();cut[~keep,3]=0
    return keep,cut

# V0.5.9: brow turn toward the nose (degrees, + raises the inner end) and lift.
BROWS={'happy':(0,-1.5),'angry':(-12,1),'sad':(11,-1),'surprised':(0,-4)}

@lru_cache(maxsize=256)
def eye_patch(name,view,index,lid,scared,emotion=None):
    """(box, RGBA) replacement for one eye and brow."""
    box,a,eyehole,eyefill,browhole,browfill,cut=_parts(name,view,index);eye,brow=EYES[name][view][index]
    x0,y0,x1,y1=box;w,h=x1-x0,y1-y0;cx,cy,rx,ry=eye;out=a.copy();S=6
    if emotion in BROWS and not scared:browhole,cut=_brow_only(browhole,cut,brow_mask(name,view,index))
    if scared or emotion in BROWS:out[browhole,:3]=browfill[browhole]
    if scared or lid:
        if scared or lid==LIDS:out[eyehole,:3]=eyefill[eyehole]
    im=Image.fromarray(np.uint8(np.clip(out,0,255)),'RGBA');big=Image.new('RGBA',(w*S,h*S));d=ImageDraw.Draw(big)
    def P(x,y):return ((x-x0)*S,(y-y0)*S)
    def ellipse(x,y,ax,ay,**k):p=P(x-ax,y-ay);q=P(x+ax,y+ay);d.ellipse((*p,*q),**k)
    k=1.07 if scared else 1.
    if scared and lid<LIDS:
        # Wide eye, small pupil. Side iris stays at the front of the eye.
        fx=cx+(rx*.38 if view=='side' else (rx*.12 if index==0 else -rx*.12))
        ellipse(cx,cy,rx*k,ry*k,fill=INK);ellipse(cx,cy+.5,rx*k-1.3,ry*k-1.4,fill=(255,253,248,255))
        ellipse(fx,cy+.6,rx*(.30 if view=='side' else .37),ry*.40,fill=(70,34,18,255));ellipse(fx,cy+.6,rx*(.19 if view=='side' else .24),ry*.27,fill=(14,8,8,255))
        ellipse(fx+rx*.12,cy-ry*.12,max(.9,rx*.09),max(.9,ry*.09),fill=(255,255,255,255))
    if lid:
        # Upper lid follows the eye ellipse; a closed eye is one lash line.
        cover=lid/LIDS;line=cy-ry+2*ry*(.16+.56*cover)
        if lid<LIDS:
            fill=Image.fromarray(np.uint8(np.clip(eyefill,0,255)),'RGB').resize(big.size,Image.Resampling.BILINEAR).convert('RGBA')
            m=Image.new('L',big.size);md=ImageDraw.Draw(m);p=P(cx-rx*k-1.2,cy-ry*k-1.2);q=P(cx+rx*k+1.2,cy+ry*k+1.2);md.ellipse((*p,*q),fill=255);md.rectangle((0,(line-y0)*S,w*S,h*S),fill=0);big.paste(fill,(0,0),m)
        half=rx*(math.sqrt(max(0.,1-((line-cy)/ry)**2)) if lid<LIDS else .94);bend=1.2 if lid<LIDS else ry*.22
        pts=[P(cx+half*u,line+bend*(1-u*u)-(0 if lid<LIDS else bend*.4)) for u in np.linspace(-1,1,21)];d=ImageDraw.Draw(big);d.line(pts,fill=INK,width=round(1.9*S),joint='curve')
        for x,y in (pts[0],pts[-1]):d.ellipse((x-.9*S,y-.9*S,x+.9*S,y+.9*S),fill=INK)
    small=np.asarray(big).astype(np.float32);al=small[...,3:]/255;q=np.dstack([small[...,:3]*al,small[...,3:]]).reshape(h,S,w,S,4).mean((1,3));al=np.maximum(q[...,3:]/255,1e-6)
    im.alpha_composite(Image.fromarray(np.uint8(np.clip(np.rint(np.dstack([q[...,:3]/al,q[...,3:]])),0,255)),'RGBA'))
    if scared:
        # Raise the inner end of each brow.
        turn=(13 if view=='side' or index==0 else -13);b=Image.fromarray(np.uint8(np.clip(cut,0,255)),'RGBA')
        b=b.rotate(turn,Image.Resampling.BICUBIC,center=((brow[0]+brow[2])/2-x0,(brow[1]+brow[3])/2-y0),translate=(0,-3));im.alpha_composite(b)
    elif emotion in BROWS:
        turn,lift=BROWS[emotion];turn=turn if view=='side' or index==0 else -turn
        b=Image.fromarray(np.uint8(np.clip(cut,0,255)),'RGBA')
        b=b.rotate(turn,Image.Resampling.BICUBIC,center=((brow[0]+brow[2])/2-x0,(brow[1]+brow[3])/2-y0),translate=(0,lift));im.alpha_composite(b)
    result=np.array(im);result[...,3]=np.uint8(a[...,3]);return box,Image.fromarray(result,'RGBA')

def apply_eyes(posed,name,view,lid,scared,*rest):
    # rest is (delta,) or, since V0.5.9, (emotion, delta).
    emotion,delta=(None,rest[0]) if len(rest)==1 else rest
    if view not in ('front','side') or not (lid or scared or emotion in BROWS):return posed
    from cartoon.views.view_faces import paste_patch
    for i in range(len(EYES[name][view])):
        box,patch=eye_patch(name,view,i,lid,scared,*((emotion,) if emotion in BROWS else ()));posed=paste_patch(posed,name,view,box,patch,delta)
    return posed

def blink(ident,t):
    """Deterministic lid level; people do not blink together."""
    seed=sum((i+3)*ord(c) for i,c in enumerate(ident));period=3.1+(seed%17)*.11;q=(t+(seed%29)*.13)%period
    centres=(.12,.46) if int((t+(seed%29)*.13)/period)%4==3 else (.12,)
    return max(round(LIDS*smooth(1.35-abs(q-c)/.085)) for c in centres)
