"""Build horror/night plates from this project's own approved day paintings.

Deterministic colour, sky and light work on registered art. No new painting
is claimed: composition is the same location at night. The source hash is
stored so a changed day painting is noticed.
"""
import argparse,hashlib,json,math,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
ROOT=Path(__file__).resolve().parents[1]
A=ROOT/'assets'
W,H=1280,720
# sky top/bottom colour, multiply, desaturate, moon (x,y,r), warm lights
# (polygon in 0..1), fog strength, special detail.
PLATES={
 'bg_village_night':dict(src='village.jpg',out='backgrounds/rural/bg_village_night.jpg',sky=((10,16,44),(44,62,104)),mul=(.30,.39,.62),grey=.35,moon=(.60,.13,38),lights=[(.066,.30,.112,.60),(.593,.425,.628,.50),(.683,.42,.728,.59)],fog=.16),
 'bg_haunted_haveli_ext':dict(src='backgrounds/palace_myth/bg_royal_palace_exterior.jpg',out='backgrounds/horror/bg_haunted_haveli_ext.jpg',sky=((14,10,24),(74,54,74)),mul=(.30,.33,.44),grey=.72,moon=(.72,.12,44),lights=[(.489,.46,.523,.562)],fog=.42,bats=True),
 'bg_haunted_haveli_hall':dict(src='backgrounds/palace_myth/bg_royal_court.jpg',out='backgrounds/horror/bg_haunted_haveli_hall.jpg',sky=None,mul=(.27,.30,.40),grey=.66,moon=None,lights=[],fog=.24,webs=True),
 'bg_dark_forest_fog':dict(src='backgrounds/nature/bg_forest_clearing.jpg',out='backgrounds/horror/bg_dark_forest_fog.jpg',sky=None,mul=(.25,.36,.42),grey=.62,moon=None,lights=[],fog=.62),
 'bg_cursed_banyan_tree':dict(src='backgrounds/rural/bg_panchayat.jpg',out='backgrounds/horror/bg_cursed_banyan_tree.jpg',sky=((16,12,30),(70,46,66)),mul=(.32,.34,.46),grey=.62,moon=None,lights=[],fog=.34,threads=True),
 'bg_abandoned_well_night':dict(src='well.jpg',out='backgrounds/horror/bg_abandoned_well_night.jpg',sky=((9,14,36),(44,60,92)),mul=(.29,.37,.55),grey=.60,moon=(.50,.09,30),lights=[],fog=.34),
}

def hsv(a):
    r,g,b=(a[...,i]/255 for i in range(3));v=a.max(2)/255;m=a.min(2)/255;c=v-m;s=np.where(v>0,c/np.maximum(v,1e-6),0)
    h=np.where(v==r,((g-b)/np.maximum(c,1e-6))%6,np.where(v==g,(b-r)/np.maximum(c,1e-6)+2,(r-g)/np.maximum(c,1e-6)+4))*60
    return np.where(c<1e-6,0,h),s,v

def sky_mask(a):
    h,s,v=hsv(a);y=np.linspace(0,1,a.shape[0])[:,None]
    blue=(h>183)&(h<232)&(s>.10)&(v>.55);cloud=(s<.17)&(v>.84)
    m=Image.fromarray(np.uint8((blue|cloud)&(y<.56))*255)
    # Remove specks and close antialiased holes between leaves.
    m=m.filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(.8))
    return np.asarray(m)/255.

def build(name):
    p=PLATES[name];raw=(A/p['src']).read_bytes()
    im=Image.open(A/p['src']).convert('RGB').resize((W,H),Image.Resampling.LANCZOS);a=np.asarray(im).astype(float)
    grey=a@np.array([.3,.59,.11]);base=a*(1-p['grey'])+grey[...,None]*p['grey']
    # Compress day highlights so sun patches read as faint moonlight.
    base=255*(base/255)**1.28*np.array(p['mul'])*1.32
    yy,xx=np.mgrid[0:H,0:W];rng=np.random.default_rng(420)
    if p['sky']:
        top,bottom=(np.array(c,float) for c in p['sky']);f=np.clip(yy/(H*.55),0,1)[...,None];sky=top*(1-f)+bottom*f
        layer=Image.fromarray(np.uint8(sky));d=ImageDraw.Draw(layer)
        for x,y,q in rng.random((150,3)):
            c=int(120+120*q);d.point((x*W,y*H*.5),fill=(c,c,min(255,c+20)))
            if q>.9:d.ellipse((x*W-1,y*H*.5-1,x*W+1,y*H*.5+1),fill=(235,238,250))
        sky=np.asarray(layer).astype(float)
        if p['moon']:
            mx,my,r=p['moon'];q=np.hypot(xx-mx*W,yy-my*H)
            sky+=np.exp(-(q/(r*3.2))**2)[...,None]*np.array([64,68,74]);disc=np.clip(r-q+.5,0,1)[...,None]
            face=Image.new('L',(W,H),246);fd=ImageDraw.Draw(face)
            for ox,oy,cr in ((-.35,-.2,.24),(.3,.25,.3),(.1,-.45,.16),(-.2,.45,.14)):fd.ellipse(((mx*W+(ox-cr)*r),(my*H+(oy-cr)*r),(mx*W+(ox+cr)*r),(my*H+(oy+cr)*r)),fill=222)
            face=np.asarray(face.filter(ImageFilter.GaussianBlur(2))).astype(float)[...,None]*np.array([1.,.985,.90]);sky=sky*(1-disc)+face*disc
        m=sky_mask(a)[...,None];base=base*(1-m)+sky*m
        if p['moon']:base+=(np.exp(-np.hypot(xx-p['moon'][0]*W,(yy-p['moon'][1]*H)*1.2)/(W*.30))[...,None]*np.array([16,20,28]))*(1-m)
    out=Image.fromarray(np.uint8(np.clip(base,0,255)))
    for x0,y0,x1,y1 in p['lights']:
        box=(round(x0*W),round(y0*H),round(x1*W),round(y1*H));mask=Image.new('L',(W,H));ImageDraw.Draw(mask).rectangle(box,fill=205);mask=mask.filter(ImageFilter.GaussianBlur(3))
        g=np.asarray(im).astype(float)@np.array([.3,.59,.11])/255
        lit=np.uint8(np.clip((.45+.75*g)[...,None]*np.array([255,176,74]),0,255));out=Image.composite(Image.fromarray(lit),out,mask)
        cx,cy=(x0+x1)/2*W,(y0+y1)/2*H;q=np.exp(-(np.hypot(xx-cx,yy-cy)/(W*.075))**2)[...,None];out=Image.fromarray(np.uint8(np.clip(np.asarray(out)+q*np.array([72,40,10]),0,255)))
    d=ImageDraw.Draw(out,'RGBA')
    if p.get('threads'):
        # Red wish threads wound around the trunk and tied to aerial roots.
        for k in range(9):
            y=H*(.355+.016*k)+rng.uniform(-2,2);x0,x1=W*(.312-.003*k),W*(.452+.003*k)
            pts=[(x0+(x1-x0)*i/18,y+7*math.sin(i/18*math.pi)+rng.uniform(-1,1)) for i in range(19)]
            d.line(pts,fill=(150,22,26,225),width=3)
        for x,y in ((.16,.30),(.225,.33),(.515,.30),(.56,.28),(.475,.33)):
            x*=W;y*=H;d.line((x,y,x+rng.uniform(-5,5),y+46),fill=(158,24,28,235),width=4);d.line((x+5,y,x+11,y+34),fill=(120,16,22,235),width=3)
    if p.get('bats'):
        for x,y,s in ((.44,.13,15),(.50,.085,11),(.40,.20,9),(.56,.17,12),(.62,.27,8)):
            x*=W;y*=H;d.polygon([(x,y+s*.35),(x-s*.5,y-s*.1),(x-s*1.5,y-s*.5),(x-s*1.1,y+s*.25),(x-s*.6,y+s*.2),(x,y+s*.7),(x+s*.6,y+s*.2),(x+s*1.1,y+s*.25),(x+s*1.5,y-s*.5),(x+s*.5,y-s*.1)],fill=(6,5,10,255))
    if p.get('webs'):
        for cx,cy,sx,sy,R in ((0,0,1,1,210),(W,0,-1,1,240),(W*.315,0,1,1,120)):
            angles=[(i/6)*math.pi/2 for i in range(7)]
            for t in angles:d.line((cx,cy,cx+sx*R*math.cos(t),cy+sy*R*math.sin(t)),fill=(196,204,214,105),width=1)
            for r in (.25,.42,.6,.78,.95):
                pts=[]
                for t,u in zip(angles,angles[1:]):
                    pts+=[(cx+sx*R*r*math.cos(t),cy+sy*R*r*math.sin(t)),(cx+sx*R*r*.92*math.cos((t+u)/2),cy+sy*R*r*.92*math.sin((t+u)/2))]
                pts.append((cx+sx*R*r*math.cos(angles[-1]),cy+sy*R*r*math.sin(angles[-1])));d.line(pts,fill=(196,204,214,95),width=1)
    a=np.asarray(out).astype(float)
    low=Image.fromarray(np.uint8(rng.uniform(60,255,(7,14)))).resize((W,H),Image.Resampling.BICUBIC);n=np.asarray(low)/255
    band=np.exp(-((yy/H-.60)/.20)**2)*n*p['fog'];a=a*(1-band[...,None])+np.array([112,126,140])*band[...,None]
    edge=np.clip((((xx/W-.5)/.62)**2+((yy/H-.5)/.66)**2)-.55,0,1)[...,None]*.62;a*=1-edge
    return Image.fromarray(np.uint8(np.clip(a,0,255))),hashlib.sha256(raw).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output-root',type=Path,default=A);ap.add_argument('--overwrite',action='store_true');a=ap.parse_args();rows={}
    for name,p in PLATES.items():
        dest=a.output_root/p['out']
        if dest.exists() and not a.overwrite:raise SystemExit(f'{dest} exists; pass --overwrite')
        dest.parent.mkdir(parents=True,exist_ok=True);im,sha=build(name);im.save(dest,quality=91,subsampling=0)
        rows[name]={'file':p['out'],'source':p['src'],'source_sha256':sha,'art_sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}
    print(json.dumps(rows,indent=1))
if __name__=='__main__':main()
