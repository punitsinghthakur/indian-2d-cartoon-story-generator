"""Registered mouths for the painted front/profile turnarounds (V0.4.19).

Each source face is measured separately. Only a small box around the mouth and
chin is replaced: the painted mouth is removed using surrounding skin of the
SAME sprite, the jaw is lowered, then lips, teeth and tongue are drawn. In
profile the lips are part of the silhouette, so alpha is rebuilt there too.
Rear views have no mouth and receive restrained head motion only.
"""
from functools import lru_cache
import math
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from cartoon.rigs.rigging import PAD
from cartoon.rigs.village_gait import smooth

OPEN_STEPS=10;WIDTH_STEPS=4;TILT_STEPS=5;NOD_STEPS=4
INK=(43,17,10,255);CAVITY=(74,20,20,255);TONGUE=(214,82,78,255);TEETH=(255,252,244,255)
SS=6
# front: mouth centre, half width, max opening, smile curve, chin y, rest
# shape, optional lip tint, erase polygon, lower moustache edge.
FRONT={
 'char_kid_boy':dict(c=(101,130),w=20,h=17,smile=3.5,chin=162,rest=(.85,.9),lip=None,box=(64,112,138,182),
  erase=[(75,125),(83,125),(86,127.5),(116,127.5),(119,125),(126,125),(126,133),(119,143),(110,149),(92,149),(83,143),(75,133)]),
 'char_kid_girl':dict(c=(96.5,118.5),w=17.5,h=15,smile=3.5,chin=147,rest=(.85,.9),lip=None,box=(62,104,132,168),
  erase=[(73,112),(81,112),(84,115.5),(110,115.5),(113,112),(120,112),(120,120),(112,130),(104,134),(88,134),(81,130),(73,121)]),
 'char_father_village':dict(c=(104.5,91),w=11.5,h=12,smile=1.5,chin=117,rest=(.45,.2),lip=(176,84,66,255),box=(68,76,142,137),
  erase=[(89,89),(121,89),(119,97),(113,101),(97,101),(91,97)],
  stache=[(78,90),(84,92),(90,91.5),(94,92),(99,91.5),(102,90),(105,89),(108,90),(111,91.5),(116,92),(121,91.5),(127,91),(131,89)]),
 'char_grandmother':dict(c=(124,105.5),w=19,h=13,smile=5,chin=135,rest=(0.,.4),lip=(201,103,86,255),box=(86,94,162,157),
  erase=[(103.5,102.5),(112,104.5),(125,106.5),(136,104.5),(144.5,102.5),(145,107),(139,114),(133,119.5),(116,119.5),(109,113),(104,107)]),
 'char_vegetable_seller':dict(c=(131,103),w=13,h=12,smile=1.5,chin=128,rest=(.4,.2),lip=(188,90,68,255),box=(92,90,170,148),
  erase=[(113,101),(149,101),(147,107),(141,111.5),(121,111.5),(115,107)],
  stache=[(102,100),(110,102.5),(118,104.5),(124,104.5),(128,102.5),(131,101.5),(134,102.5),(138,104.5),(146,103.5),(152,101.5),(158,98)]),
 'char_teacher_female':dict(c=(92,95.5),w=14.5,h=12,smile=4,chin=119,rest=(0.,.4),lip=(214,112,92,255),box=(60,84,124,139),
  erase=[(75,92),(80,92),(85,95.5),(99,95.5),(104,92),(109,92),(109,98),(102,105),(97,108.5),(87,108.5),(81,104),(75,98)]),
}
# side: mouth corner, upper-lip tip, closed/open lower-lip tip,
# chin y, jaw hinge x. All native source pixels, facing right.
# The chin join is read from the painted outline itself (chin_join).
SIDE={
 'char_kid_boy':dict(corner=(138.5,126),upper=(156.5,129),closed=(154,134.5),open=(149,143),chin=158,hinge=108,rest=(.72,.6),lip=None,box=(98,112,176,178),
  erase=[(132,119.5),(140,119.8),(142.5,126.5),(156,128.5),(162,129),(162,148),(145,148.5),(136,142),(132,128)]),
 'char_kid_girl':dict(corner=(125.5,116),upper=(143.5,119),closed=(141.5,124.5),open=(137,132.5),chin=145,hinge=104,rest=(.72,.6),lip=None,box=(94,104,164,162),
  erase=[(119,110),(127,110.5),(129.5,116.5),(142,118.5),(149,119),(149,139),(133,139.5),(124,132),(118,119)]),
 'char_father_village':dict(corner=(89.5,91),upper=(102,91),closed=(101,95.5),open=(99.5,100),chin=113,hinge=74,rest=(.4,.2),lip=(176,84,66,255),box=(66,80,122,130),
  erase=[(87,89),(106,89),(107,103),(97,103.5),(90,100),(87,95)],
  stache=[(79,88),(83,90),(88,90.4),(92,90),(101,90),(106,90),(110,87)]),
 'char_grandmother':dict(corner=(141,105.5),upper=(156.5,109.5),closed=(155.5,114),open=(153,119.5),chin=134,hinge=128,rest=(0.,.4),lip=(190,90,76,255),box=(116,98,172,152),
  erase=[(140.5,106),(147,107.7),(158,109.5),(163,110),(163,122),(149,122.5),(143,115),(139.5,109)]),
 'char_vegetable_seller':dict(corner=(189.5,105.5),upper=(204,109),closed=(202.5,113),open=(201,118),chin=130,hinge=172,rest=(.15,.2),lip=(188,90,68,255),box=(160,96,216,146),
  erase=[(186,104),(210,104),(210,121),(198,121.5),(189,114),(185,107)],
  stache=[(180,102),(184,104.5),(189,105.5),(195,107.5),(202,108.4),(208,106.4),(210,103)]),
 'char_teacher_female':dict(corner=(107.5,92),upper=(120,95),closed=(119,99.5),open=(116.5,104),chin=113,hinge=92,rest=(0.,.4),lip=(222,116,92,255),box=(82,84,138,130),
  erase=[(103,88),(108,89),(112,93),(120,94.5),(125,95),(125,107),(113,107.5),(106,100),(102,93)]),
}
FACES={'front':FRONT,'side':SIDE}
# Distance of the head from the neck pivot; seller's basket must stay still.
HEAD_GATE={('char_vegetable_seller','front'):(131,50,26),('char_vegetable_seller','side'):(165,48,22),('char_vegetable_seller','back'):(125,50,26)}
CHIN_BACK={'char_kid_boy':150,'char_kid_girl':140,'char_father_village':112,'char_grandmother':126,'char_vegetable_seller':122,'char_teacher_female':116}

# Lips of a frightened face: slightly open, corners down.
SCARED_REST=(.22,-.25)

def rest_shape(name,view):
    return FACES[view][name]['rest'] if view in FACES else (0.,0.)

def quantize(mouth):
    return round(max(0.,min(1.,mouth[0]))*OPEN_STEPS),round(max(-1.,min(1.,mouth[1]))*WIDTH_STEPS)

def _mask(size,points,origin,scale=1):
    m=Image.new('L',size);ImageDraw.Draw(m).polygon([((x-origin[0])*scale,(y-origin[1])*scale) for x,y in points],fill=255);return m

def _above(cfg):
    line=cfg['stache'];return [(line[0][0]-20,-50),(line[0][0]-20,line[0][1])]+line+[(line[-1][0]+20,line[-1][1]),(line[-1][0]+20,-50)]

@lru_cache(maxsize=16)
def clean_face(name,view):
    """RGBA crop with skin instead of a mouth, and the removed-pixel mask."""
    from cartoon.views.character_views import source
    cfg=FACES[view][name];x0,y0,x1,y1=cfg['box'];im=source(name,view)
    a=np.array(im.crop(cfg['box'])).astype(float)
    hole=np.asarray(_mask((x1-x0,y1-y0),cfg['erase'],(x0,y0)))>0
    if 'stache' in cfg:hole&=~(np.asarray(_mask((x1-x0,y1-y0),_above(cfg),(x0,y0)))>0)
    r,g,b,al=a.transpose(2,0,1)
    skin=(al>240)&(r>195)&(r-b>70)&(g>105)&~hole
    # Diffuse nearby skin only: outlines, hair and transparent pixels excluded.
    near=np.asarray(Image.fromarray(np.uint8(hole*255)).filter(ImageFilter.MaxFilter(9)))>0
    known=skin&near;color=np.where(known[...,None],a[...,:3],0.);weight=known.astype(float)
    if known.sum()<12:raise ValueError(f'{name}/{view}: no registered skin around mouth')
    mean=color[known].mean(0);fill=np.where(known[...,None],a[...,:3],mean)
    for _ in range(260):
        p=np.pad(fill,((1,1),(1,1),(0,0)),'edge')
        average=(p[:-2,1:-1]+p[2:,1:-1]+p[1:-1,:-2]+p[1:-1,2:])/4
        fill=np.where(known[...,None],a[...,:3],average)
    return a,hole,fill

@lru_cache(maxsize=8)
def chin_join(name):
    """Centre of the original chin outline on the first two kept rows."""
    from cartoon.views.character_views import source
    cfg=SIDE[name];a=np.array(source(name,'side')).astype(int);row=math.ceil(max(p[1] for p in cfg['erase']))+1;out=[]
    for y in (row,row+2):
        dark=np.flatnonzero((a[y,:,3]>120)&(a[y,:,0]<130));dark=dark[(dark>cfg['corner'][0]-12)&(dark<=cfg['upper'][0]+3)]
        if not len(dark):raise ValueError(f'{name}: chin outline not found')
        last=dark[dark>=dark.max()-3];out.append((float(last.mean())+.5,y+.5))
    return tuple(out)

def _drop(a,cfg,view,amount,extra=None):
    """Lower chin with a tapered inverse sample; hair and neck stay fixed."""
    if amount<=0:return a
    x0,y0,x1,y1=cfg['box'];Y,X=np.mgrid[y0:y1,x0:x1].astype(float)
    top=(cfg['c'][1] if view=='front' else cfg['corner'][1])+1.
    bottom=y1-1.
    down=smooth((Y-top)/max(6.,(cfg['chin']-top)*.55))*(1-smooth((Y-cfg['chin']-2)/(bottom-cfg['chin']-2)))
    if view=='front':side=1-smooth((np.abs(X-cfg['c'][0])-cfg['w']*.75)/((x1-x0)/2-cfg['w']*.75))
    else:side=smooth((X-cfg['hinge'])/(cfg['open'][0]-cfg['hinge']))
    dy=amount*down*side;dx=np.zeros_like(dy) if view=='front' else -.28*dy
    sx=np.clip(X-dx-x0,0,x1-x0-1.001);sy=np.clip(Y-dy-y0,0,y1-y0-1.001)
    ix=sx.astype(int);iy=sy.astype(int);fx=(sx-ix)[...,None];fy=(sy-iy)[...,None]
    q=a.copy();q[...,:3]*=q[...,3:]/255
    out=(q[iy,ix]*(1-fx)+q[iy,ix+1]*fx)*(1-fy)+(q[iy+1,ix]*(1-fx)+q[iy+1,ix+1]*fx)*fy
    al=np.maximum(out[...,3:],1e-6);out[...,:3]=out[...,:3]*255/al
    return out

def _bezier(a,b,c,n=14):
    return [((1-t)**2*a[0]+2*t*(1-t)*b[0]+t*t*c[0],(1-t)**2*a[1]+2*t*(1-t)*b[1]+t*t*c[1]) for t in (i/n for i in range(n+1))]

class _Pen:
    def __init__(self,cfg):
        self.o=cfg['box'][:2];self.size=((cfg['box'][2]-cfg['box'][0])*SS,(cfg['box'][3]-cfg['box'][1])*SS)
        self.im=Image.new('RGBA',self.size)
    def pts(self,p):return [((x-self.o[0])*SS,(y-self.o[1])*SS) for x,y in p]
    def fill(self,p,color,clip=None):
        layer=Image.new('RGBA',self.size);ImageDraw.Draw(layer).polygon(self.pts(p),fill=color)
        if clip is not None:layer=Image.composite(layer,Image.new('RGBA',self.size),clip)
        self.im.alpha_composite(layer)
    def mask(self,p):
        m=Image.new('L',self.size);ImageDraw.Draw(m).polygon(self.pts(p),fill=255);return m
    def line(self,p,width,color=INK):
        d=ImageDraw.Draw(self.im);q=self.pts(p);w=width*SS
        for a,b in zip(q,q[1:]):d.line((a,b),fill=color,width=max(1,round(w)))
        for x,y in q:d.ellipse((x-w/2,y-w/2,x+w/2,y+w/2),fill=color)

def _front(pen,cfg,o,w,scared=0):
    cx,cy=cfg['c'];spread=1+(.10*w if w>0 else .50*w)-(.10*o if w<=0 else 0)
    hw=cfg['w']*spread;H=cfg['h']*o*(1. if w>=0 else 1+.12*w)
    curve=cfg['smile']*(1+.35*w if w>=0 else 1+.9*w)
    if scared:curve=-max(1.5,cfg['smile']*.75);cy+=2.2;hw*=.82
    n=28;top=[];bottom=[]
    for i in range(n+1):
        u=-1+2*i/n;x=cx+hw*u;base=cy+curve*(1-u*u)
        env=math.sqrt(max(0.,1-u*u));top.append((x,base-H*.24*env*(1. if w<0 else 1-.75*w)))
        bottom.append((x,base+H*.80*env))
    if cfg['lip']:
        # Soft painted lower lip, tapered into both corners.
        lip=[(x,y+.4) for x,y in bottom]+[(x,y+(3.1 if o<.15 else 2.6)*max(0.,1-(abs(x-cx)/hw/.78)**2)) for x,y in reversed(bottom)]
        pen.fill(lip,cfg['lip'])
    if o>=.05:
        shape=top+bottom[::-1];clip=pen.mask(shape);pen.fill(shape,CAVITY)
        if o>.34:
            ty=bottom[n//2][1];r=hw*.62;h=H*.42
            pen.fill([(cx+r*math.cos(a),ty+1+h*math.sin(a)) for a in (k*math.tau/40 for k in range(40))],TONGUE,clip)
        if w>-.45 and o>.10:
            band=min(4.2,H*.30);start=top
            if 'stache' in cfg:
                # Teeth start below the moustache, not behind it.
                xs=[p[0] for p in cfg['stache']];ys=[p[1] for p in cfg['stache']]
                start=[(x,max(y,float(np.interp(x,xs,ys)))) for x,y in top]
            teeth=[p for p in start if abs(p[0]-cx)<hw*.80]
            pen.fill(teeth+[(x,y+band*(1-.5*((x-cx)/hw)**2)) for x,y in reversed(teeth)],TEETH,clip)
        pen.line(bottom,1.25)
    if 'stache' not in cfg:pen.line(top,1.45)
    if w>=0 and not scared and 'stache' not in cfg:
        for s,p in ((-1,top[0]),(1,top[-1])):pen.line([(p[0]-s*.3,p[1]+1.3),(p[0]+s*1.1,p[1]-1.5)],1.1)

def _side(pen,cfg,o,w,fill,hole,drop,join,scared=0):
    round_=max(0.,-w);C=cfg['corner'];C=(C[0]+4*scared,C[1]+5.5*scared);U=cfg['upper'];J,K=((x-.28*drop,y+drop) for x,y in join)
    C=(C[0]+(U[0]-C[0])*(.42*round_-.05*max(0.,w)),C[1]+(U[1]-C[1])*.42*round_)
    k=o*(1-.35*round_);L=tuple(a+(b-a)*k for a,b in zip(cfg['closed'],cfg['open']))
    L=(L[0]+1.4*round_,L[1]+drop*.5)
    inner=(L[0]-1.6,L[1]-2.7)
    # Closed lips meet: remove the wedge smoothly instead of a one-frame pop.
    lift=max(0.,1-o/.12);inner=(inner[0]*(1-lift)+(U[0]-1.2)*lift,inner[1]*(1-lift)+(U[1]+.5)*lift)
    upper=_bezier(C,((C[0]+U[0])/2,(C[1]+U[1])/2+1.),U)
    lower=_bezier(C,(C[0]+(inner[0]-C[0])*.42,inner[1]+(U[1]-C[1])*.10),inner)
    front=_bezier(U,((U[0]+inner[0])/2-1.8*o,(U[1]+inner[1])/2),inner,8)
    # A small notch below the lip, then overlap the original chin outline.
    lip=_bezier(inner,(L[0]+1.1,L[1]-2.),L,7)+_bezier(L,(J[0]+(L[0]-J[0])*.45,L[1]+(J[1]-L[1])*.42),J,8)[1:]+[K]
    x0,y0,x1,y1=cfg['box'];far=x0-5
    skin=pen.mask([(far,y0-5),(U[0],y0-5),U]+front+lip+[J,K,(K[0],y1+5),(far,y1+5)])
    hole=Image.fromarray(np.uint8(hole*255)).resize(pen.size,Image.Resampling.NEAREST)
    patch=Image.fromarray(np.uint8(np.clip(fill,0,255)),'RGB').resize(pen.size,Image.Resampling.BILINEAR).convert('RGBA')
    pen.im.paste(patch,(0,0),Image.fromarray(np.minimum(np.asarray(skin),np.asarray(hole))))
    if cfg['lip']:
        clip=skin
        # Thin crescent under the lip line, tapered toward the mouth corner.
        part=lower[len(lower)//2:];n=len(part)-1
        tint=part+[lip[4]]+[(x-.4,y+2.7*(i/n)**.7) for i,(x,y) in reversed(list(enumerate(part)))]
        pen.fill(tint,cfg['lip'],clip)
    if o>=.05:
        shape=upper+front[1:]+lower[::-1];clip=pen.mask(shape);pen.fill(shape,CAVITY)
        if o>.34:
            q=lower[int(len(lower)*.68)];r=(inner[0]-C[0])*.42;h=(inner[1]-U[1])*.42
            pen.fill([(q[0]+r*math.cos(a),q[1]+h*math.sin(a)) for a in (i*math.tau/36 for i in range(36))],TONGUE,clip)
        if w>-.45 and o>.10:
            band=min(3.8,(inner[1]-U[1])*.36);t=upper[3:-1]
            if 'stache' in cfg:t=[(x,y+.8) for x,y in t]
            pen.fill(t+[(x,y+band) for x,y in reversed(t)],TEETH,clip)
        pen.line(lower,1.2);pen.line(front,1.0)
    pen.line(upper,1.4);pen.line(lip,1.75)
    if w>=0 and not scared and 'stache' not in cfg:pen.line([(C[0]+.4,C[1]+1.4),(C[0]-.9,C[1]-1.6)],1.1)

@lru_cache(maxsize=512)
def face_patch(name,view,open_i,width_i,scared=0):
    """Native-resolution RGBA replacement for this face's registered box."""
    cfg=FACES[view][name];o=open_i/OPEN_STEPS;w=width_i/WIDTH_STEPS
    a,hole,fill=clean_face(name,view);drop=(cfg['chin']-(cfg['c'][1] if view=='front' else cfg['corner'][1]))*.115*o
    base=a.copy()
    if view=='front':base[hole,:3]=fill[hole]
    else:
        # Skin stays opaque during the warp; the new lip silhouette cuts it.
        base[hole,:3]=fill[hole];base[hole,3]=255
    base=_drop(base,cfg,view,drop);pen=_Pen(cfg)
    if view=='side':
        shifted=_drop(np.dstack([np.repeat(hole[...,None]*255.,3,2),np.full(hole.shape,255.)]),cfg,view,drop)[...,0]>6
        hole=hole|shifted;base[hole]=0
        if 'stache' in cfg:
            keep=np.asarray(_mask(hole.shape[::-1],_above(cfg),cfg['box'][:2]))>0
            hole=hole&~keep;base[keep]=a[keep]
        base[hole]=0
        _side(pen,cfg,o,w,fill,hole,drop,chin_join(name),scared)
    else:_front(pen,cfg,o,w,scared)
    out=Image.fromarray(np.uint8(np.clip(np.rint(base),0,255)),'RGBA')
    big=out.resize(pen.size,Image.Resampling.NEAREST);big.alpha_composite(pen.im)
    q=np.asarray(big).astype(np.float32);al=q[...,3:]/255;q=np.dstack([q[...,:3]*al,q[...,3:]])
    h,ww=hole.shape;q=q.reshape(h,SS,ww,SS,4).mean((1,3));al=np.maximum(q[...,3:]/255,1e-6)
    result=np.dstack([q[...,:3]/al,q[...,3:]])
    if 'stache' in cfg:
        keep=np.asarray(_mask((ww,h),_above(cfg),cfg['box'][:2]))>0;result[keep]=a[keep]
    # Exact painted pixels on the border keep the replacement seamless.
    edge=np.zeros((h,ww),bool);edge[:1]=edge[-1:]=True;edge[:,:1]=edge[:,-1:]=True;result[edge]=a[edge]
    return Image.fromarray(np.uint8(np.clip(np.rint(result),0,255)),'RGBA')

def paste_patch(posed,name,view,box,patch,delta):
    """Replace only the pixels this patch really changes, moved by delta, so
    body pixels that the walking mesh moved are never overwritten."""
    from cartoon.views.character_views import source
    x0,y0,x1,y1=box;dx,dy=delta;out=posed.copy();original=source(name,view).crop((x0-4,y0-4,x1+4,y1+4))
    full=original.copy();full.paste(patch,(4,4))
    diff=np.abs(np.asarray(full).astype(int)-np.asarray(original).astype(int)).max(2)>2
    mask=Image.fromarray(np.uint8(diff*255)).filter(ImageFilter.MaxFilter(3))
    ix,iy=math.floor(dx),math.floor(dy);fx,fy=dx-ix,dy-iy
    if fx or fy:
        shift=(1,0,-fx,0,1,-fy);full=full.transform(full.size,Image.Transform.AFFINE,shift,Image.Resampling.BILINEAR)
        mask=mask.transform(mask.size,Image.Transform.AFFINE,shift,Image.Resampling.BILINEAR).point(lambda v:255 if v else 0)
    inside=(1,1,full.width-1,full.height-1)
    out.paste(full.crop(inside),(x0-3+PAD+ix,y0-3+PAD+iy),mask.crop(inside));return out

def apply_mouth(posed,name,view,mouth,delta):
    """Mouth for a pose; delta is the measured head translation of that pose."""
    if mouth is None or view not in FACES:return posed
    return paste_patch(posed,name,view,FACES[view][name]['box'],face_patch(name,view,*mouth),delta)

def head_quant(motion):
    return round(motion[0]*TILT_STEPS),round(motion[1]*NOD_STEPS)

def apply_head(im,name,view,neck,tilt_i,nod_i):
    """Small rotation/nod about the neck, tapered before the shoulders."""
    if not tilt_i and not nod_i:return im
    angle=(.020 if view!='side' else .012)*tilt_i/TILT_STEPS+(.026 if view=='side' else 0.)*nod_i/NOD_STEPS
    dip=(1.8 if view!='side' else .6)*nod_i/NOD_STEPS
    chin=FACES[view][name]['chin'] if view in FACES else CHIN_BACK[name]
    nx,ny=neck[0]+PAD,neck[1]+PAD;limit=min(im.height,round(chin+PAD+52));step=10
    xs=list(range(0,im.width,step))+[im.width];ys=list(range(0,limit,step))+[limit]
    X,Y=np.meshgrid(np.array(xs,float),np.array(ys,float))
    k=1-smooth((Y-PAD-chin+6)/44)
    if (name,view) in HEAD_GATE:
        cx,r,s=HEAD_GATE[name,view];k=k*(1-smooth((np.abs(X-PAD-cx)-r)/s))
    U=X+k*(angle*(Y-ny));V=Y-k*(angle*(X-nx)+dip);mesh=[]
    for j,(t,b) in enumerate(zip(ys,ys[1:])):
        for i,(l,r) in enumerate(zip(xs,xs[1:])):
            mesh.append(((l,t,r,b),tuple(float(v) for p in ((j,i),(j+1,i),(j+1,i+1),(j,i+1)) for v in (U[p],V[p]))))
    out=im.copy();out.paste(im.transform((im.width,limit),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR),(0,0));return out
