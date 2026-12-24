"""Horror looks and spirit motion on top of existing measured rigs (V0.4.20).

A registry entry with renderer "variant_rig" names an approved base character
and a look. The base rig keeps doing pose, walk, lip sync and blinking; this
module recolours the finished sprite and adds hair, glowing eyes, transparency
and drifting. A new character of this kind needs registry data, no new code.

look = {
  "recolor":[{"from":"cloth","to":[r,g,b],"ref":0.5}, ...],   # or "mono"
  "eyes":[r,g,b], "hair":"loose", "spirit":{"alpha":.8,"glow":[r,g,b],"smoke":false}
}
"""
from functools import lru_cache
import json,math
import numpy as np
from PIL import Image,ImageChops,ImageDraw,ImageFilter,ImageOps

# Material classes of this project's paintings: hue, saturation, value ranges.
MATERIALS={
 'skin':((8,34),(.28,.80),(.62,1.3)),'gold':((34,56),(.45,1.3),(.42,1.3)),'cloth':((60,345),(.22,1.3),(.12,1.3)),
 'saffron':((8,37),(.80,1.3),(.40,1.3)),'white':((0,360),(-1,.24),(.62,1.3)),'grey_hair':((0,360),(-1,.24),(.30,.80)),
 'brown_hair':((0,40),(.30,1.3),(.12,.40)),'red':((345,366),(.55,1.3),(.4,1.3)),
}
LOOK_KEYS={'recolor','mono','eyes','hair','spirit'}
# Eye centres/radii for three-quarter bases; turnaround eyes are in view_eyes.
HAIR={'char_teacher_female':{'front':(91,52,55,150),'back':(90,52,55,150),'side':(56,58,52,150),'three_quarter':(98,52,57,150)}}

def validate_look(look):
    if not isinstance(look,dict) or not look or set(look)-LOOK_KEYS:raise ValueError(f'look supports only {sorted(LOOK_KEYS)}')
    def rgb(c):
        if not isinstance(c,list) or len(c)!=3 or not all(isinstance(v,(int,float)) and 0<=v<=255 for v in c):raise ValueError('look colours are [r,g,b] in 0..255')
    for rule in look.get('recolor',[]):
        if set(rule)-{'from','to','ref'} or rule.get('from') not in MATERIALS or not .05<=rule.get('ref',.8)<=1:raise ValueError(f'recolor needs from {sorted(MATERIALS)}, to, ref')
        rgb(rule['to'])
    for k in ('mono','eyes'):
        if k in look:rgb(look[k])
    if look.get('hair') not in (None,'loose'):raise ValueError("hair must be 'loose'")
    sp=look.get('spirit')
    if sp is not None:
        if not isinstance(sp,dict) or set(sp)-{'alpha','glow','smoke'} or not .15<=sp.get('alpha',.8)<=1:raise ValueError('spirit supports alpha .15..1, glow, smoke')
        if 'glow' in sp:rgb(sp['glow'])

def _soft(v,lo,hi,margin):
    return np.clip(np.minimum((v-lo)/margin+.5,(hi-v)/margin+.5),0,1)

@lru_cache(maxsize=24)
def _table(key):
    """One 33-point colour table per look: fast and free of hard edges."""
    look=json.loads(key);n=33;axis=np.linspace(0,1,n);b,g,r=np.meshgrid(axis,axis,axis,indexing='ij')
    c=np.stack([r,g,b],-1);v=c.max(-1);m=c.min(-1);d=np.maximum(v-m,1e-6);s=np.where(v>0,(v-m)/np.maximum(v,1e-6),0)
    h=np.where(v==r,((g-b)/d)%6,np.where(v==g,(b-r)/d+2,(r-g)/d+4))*60;h=np.where(v-m<1e-4,0,h)
    out=c.copy()
    if 'mono' in look:
        lum=(c@np.array([.3,.59,.11]))[...,None];out=np.array(look['mono'])/255*(.10+1.12*lum**.85)
    else:
        weight=np.zeros(h.shape);acc=np.zeros(c.shape)
        for rule in look.get('recolor',[]):
            H,S,V=MATERIALS[rule['from']]
            hue=h if H[1]<=360 else np.where(h<20,h+360,h)
            w=_soft(hue,*H,5)*_soft(s,*S,.08)*_soft(v,*V,.07)
            shade=np.minimum(1.35,v/rule.get('ref',.8))[...,None];new=np.array(rule['to'])/255*shade
            acc+=new*w[...,None];weight+=w
        k=np.minimum(1,weight)[...,None];out=c*(1-k)+acc/np.maximum(weight,1e-6)[...,None]*k
    return ImageFilter.Color3DLUT(n,np.clip(out,0,1).astype(np.float32).ravel())

@lru_cache(maxsize=4)
def night_table():
    return ImageFilter.Color3DLUT.generate(17,lambda r,g,b:(min(1,r*.60+.012),min(1,g*.68+.018),min(1,b*.92+.035)))

@lru_cache(maxsize=4)
def variant_night_table():
    return ImageFilter.Color3DLUT.generate(17,lambda r,g,b:(min(1,r*.80+.008),min(1,g*.80+.010),min(1,b*.92+.018)))

def dim_variant(im):return recolor(im,variant_night_table())

def recolor(im,table):
    out=im.convert('RGB').filter(table).convert('RGBA');out.putalpha(im.getchannel('A'));return out

def at_night(im):return recolor(im,night_table())

def _hair(size,cx,cy,rx,length,t,front):
    """Loose wavy hair, drawn at twice the output size."""
    S=2;im=Image.new('RGBA',(size[0]*S,size[1]*S));d=ImageDraw.Draw(im);n=26
    def edge(side,k,spread):
        y=cy+length*k;wave=math.sin(t*1.7+k*5+side)*rx*.10*k+math.sin(t*2.6+k*9)*rx*.05*k
        return cx+side*rx*(1.02+spread*math.sin(min(1,k*1.5)*math.pi/2))+wave,y
    left=[edge(-1,i/n,.30) for i in range(n+1)];right=[edge(1,i/n,.30) for i in range(n+1)]
    ends=[];m=15
    for i in range(m+1):
        q=i/m;x=right[-1][0]*(1-q)+left[-1][0]*q;ends.append((x,right[-1][1]+(rx*.42 if i%2 else -rx*.20)*(.6+.4*math.sin(i*2.1))))
    crown=[(cx+rx*1.02*math.cos(a),cy+rx*.98*math.sin(a)) for a in np.linspace(math.pi,2*math.pi,20)]
    body=crown+right+ends+left[::-1];P=lambda p:[(x*S,y*S) for x,y in p]
    d.polygon(P(body),fill=(17,12,18,255))
    for j in range(9):
        u=-.86+j*.215;line=[]
        for i in range(n+1):
            k=i/n;a=left[i];b=right[i];line.append((a[0]+(b[0]-a[0])*(u+1)/2,a[1]))
        d.line(P(line),fill=(47,38,52,255) if j%2 else (4,3,6,255),width=max(1,round(rx*.035*S)))
    return im.resize(size,Image.Resampling.LANCZOS)

def _locks(size,points,width,t):
    S=3;im=Image.new('RGBA',(size[0]*S,size[1]*S));d=ImageDraw.Draw(im)
    for x0,y0,length,lean in points:
        n=22;mid=[(x0+lean*(i/n)**1.2*length+math.sin(t*1.9+i*.33+x0)*width*.55*(i/n),y0+length*i/n) for i in range(n+1)]
        half=[width*min(1,(i/n)*7)**.6*(.40+.60*math.sin(math.pi*min(1,.18+i/n*.55)))*(1-(i/n)**3) for i in range(n+1)]
        poly=[(x-w,y) for (x,y),w in zip(mid,half)]+[(x+w,y) for (x,y),w in reversed(list(zip(mid,half)))]
        d.polygon([(x*S,y*S) for x,y in poly],fill=(17,12,18,255));d.line([(x*S,y*S) for x,y in mid[:-3]],fill=(50,40,55,255),width=max(1,round(width*.16*S)))
    return im.resize(size,Image.Resampling.LANCZOS)

# Painted three-quarter eyes, measured on the source art.
THREE_QUARTER_EYES={
 'char_queen':[(93,94,8.5,8.5),(121,91,6,8)],'char_princess':[(121.5,88.5,9,8.5),(150.5,85,6,8)],
 'char_sage_rishi':[(94,87.5,8,8.5),(120,84,5.5,7.5)],'char_shopkeeper':[(109,51.5,9,9),(139,48.5,6,8)],
 'char_father_village':[(97.5,58.5,7.5,7),(126,56,6,6.5)],'char_teacher_female':[(81,77,10,9.5),(119,74.5,8,9)],
}

def _eyes(base,view):
    if view in ('front','side'):
        from cartoon.views.view_eyes import EYES
        return [e[0] for e in EYES[base][view]] if base in EYES else []
    if view=='back':return []
    return THREE_QUARTER_EYES.get(base,[])

def native_anchor(base,view):
    from cartoon.views.character_views import PROFILES,spec
    if view=='three_quarter':
        from cartoon.rigs.village_rig import ALL_PROFILES
        w,h=ALL_PROFILES[base]['size'];return w*.5,h
    from cartoon.rigs.village_turnaround_rigs import RIGS
    w,h=spec(base,view)[1];return ((RIGS[base]['anchor'] if base in RIGS else 89) if view=='side' else w/2),h

def apply_look(sprite,ax,ay,entry,view,facing,height,t,lid=0,ident='',fade=1.):
    """Return a recoloured/decorated sprite and its new anchor."""
    base=entry['base'];look=entry['look'];an,h=native_anchor(base,view);k=height/h;sign=-1 if facing=='left' and view in ('side','three_quarter') else 1
    phase=sum(map(ord,ident))%31*.2;pad=round(height*.16);size=(sprite.width+2*pad,sprite.height+2*pad)
    table=_table(json.dumps({q:look[q] for q in ('recolor','mono') if q in look},sort_keys=True))
    body=Image.new('RGBA',size);body.paste(recolor(sprite,table),(pad,pad));ax+=pad;ay+=pad
    def P(x,y):return ax+(x-an)*k*sign,ay+(y-h)*k
    out=body
    if look.get('hair')=='loose':
        cx,cy,rx,_=HAIR[base][view];X,Y=P(cx,cy);mass=_hair(size,X,Y,rx*k,(245 if view!='back' else 262)*k,t+phase,view)
        if view=='back':out=body.copy();out.alpha_composite(mass)
        else:
            out=mass;out.alpha_composite(body)
            if view=='side':locks=[(*P(80,46),196*k,-.13*sign)]
            elif view=='front':locks=[(*P(47,60),205*k,-.02),(*P(136,60),190*k,.02)]
            else:locks=[(*P(56,60),200*k,-.02*sign)]
            out.alpha_composite(_locks(size,locks,(12 if view!='side' else 15)*k,t+phase))
    if look.get('eyes') and lid<3:
        color=tuple(int(v) for v in look['eyes']);pulse=.82+.18*math.sin(t*3.1+phase);S=4
        for ex,ey,rx,ry in _eyes(base,view):
            X,Y=P(ex,ey);r=max(3,round(max(rx,ry)*k*2.4));n=2*r+1
            yy,xx=np.mgrid[-r:r+1,-r:r+1]/r;glow=np.clip(1-np.hypot(xx,yy),0,1)**2*150*pulse
            halo=Image.new('RGBA',(n,n),(*color,0));halo.putalpha(Image.fromarray(np.uint8(glow)))
            e=Image.new('RGBA',(n*S,n*S));d=ImageDraw.Draw(e);c=(r+.5)*S;a=rx*k*.84*S;b=ry*k*.80*(1-lid/3)*S
            d.ellipse((c-a,c-b,c+a,c+b),fill=(*color,255));d.ellipse((c-a*.62,c-b*.62,c+a*.62,c+b*.62),fill=tuple(min(255,int(v*.45+145)) for v in color)+(255,))
            if 'mono' not in look:d.ellipse((c-a*.20,c-b*.52,c+a*.20,c+b*.52),fill=(22,3,5,255))
            e=e.resize((n,n),Image.Resampling.LANCZOS);px,py=round(X)-r,round(Y)-r
            for layer in (halo,e):
                full=Image.new('RGBA',size);full.paste(layer,(px,py));out=Image.alpha_composite(out,full)
    sp=look.get('spirit')
    if sp is not None:out=_spirit(out,ay,height,sp,t+phase)
    if fade<1:out.putalpha(out.getchannel('A').point(lambda v:round(v*max(0,fade))))
    return out,ax,ay

def _spirit(im,ay,height,sp,t):
    """Wavering, legless, translucent body with a soft halo."""
    a=np.asarray(im);h,w=a.shape[:2];rel=(np.arange(h)-(ay-height))/height
    grow=np.clip((rel-.45)/.55,0,1.3);smoke=sp.get('smoke',False)
    shift=(np.sin(rel*13-t*2.6)*grow*height*(.030 if smoke else .020)+np.sin(rel*29-t*4.1)*grow*height*.008)
    if smoke:shift+=np.sin(rel*47-t*5)*height*.004
    ix=np.arange(w)[None,:]-shift[:,None];x0=np.floor(ix).astype(int);f=(ix-x0)[...,None].astype(np.float32);x1=np.clip(x0+1,0,w-1);x0=np.clip(x0,0,w-1);rows=np.arange(h)[:,None]
    q=a.astype(np.float32);q[...,:3]*=q[...,3:]/255;q=q[rows,x0]*(1-f)+q[rows,x1]*f;al=q[...,3:]
    q[...,:3]=q[...,:3]*255/np.maximum(al,1e-3)
    ragged=.045*np.sin(np.arange(w)/height*46+t*1.8)+.03*np.sin(np.arange(w)/height*97-t*2.3)
    foot=1-np.clip((rel[:,None]+ragged[None,:]-.60)/.34,0,1);foot=foot*foot*(3-2*foot)
    q[...,3]=al[...,0]*foot*sp.get('alpha',.8);body=Image.fromarray(np.uint8(np.clip(q,0,255)),'RGBA')
    if 'glow' not in sp:return body
    small=body.getchannel('A').resize((max(1,w//4),max(1,h//4)),Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(height*.012));halo=Image.new('RGBA',(w,h),(*[int(v) for v in sp['glow']],0))
    halo.putalpha(small.resize((w,h),Image.Resampling.BILINEAR).point(lambda v:round(v*(.62+.10*math.sin(t*1.9)))));halo.alpha_composite(body);return halo

def hover(ident,t,height):
    """Vertical drift in pixels (up is negative)."""
    p=sum(map(ord,ident))%31*.2;return -height*(.045+.018*math.sin(t*1.55+p)+.006*math.sin(t*3.7+p))

def visibility(actor,t,duration):
    """Optional appear/vanish scene fractions, eased."""
    v=actor.get('visibility');q=t/max(.001,duration)
    if not v:return 1.
    def ease(x):x=max(0.,min(1.,x));return x*x*(3-2*x)
    out=1.
    if 'appear' in v:a,b=v['appear'];out*=ease((q-a)/(b-a))
    if 'vanish' in v:a,b=v['vanish'];out*=1-ease((q-a)/(b-a))
    return out

def validate_visibility(v):
    if not isinstance(v,dict) or not v or set(v)-{'appear','vanish'}:raise ValueError('visibility supports appear and vanish')
    for pair in v.values():
        if not isinstance(pair,list) or len(pair)!=2 or not all(isinstance(x,(int,float)) and 0<=x<=1 for x in pair) or pair[0]>=pair[1]:raise ValueError('visibility ranges are increasing scene fractions')
    if 'appear' in v and 'vanish' in v and v['appear'][1]>v['vanish'][0]:raise ValueError('appear must finish before vanish')
