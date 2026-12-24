"""Source-registered, bounded lamp flame flicker. The entire lower prop is fixed."""
from cartoon.paths import PROJECT_ROOT
from functools import lru_cache
from pathlib import Path
from math import sin,tau
import hashlib
from PIL import Image,ImageOps

ASSETS=PROJECT_ROOT/'assets'
# (relative filename, size, centre x, protected baseline y, radius x, SHA-256)
PROFILES={
 'prop_clay_diya':('props/religious/prop_clay_diya.png',(374,361),275,112,65,'a8497670b5b46741257068b72f51ae10d36755c6fe4736919c03ac76ff968dfa'),
 'prop_puja_thali':('props/religious/prop_puja_thali.png',(467,341),219,64,38,'2545d8fc5dc14aebd854b4d884b6d9a1459865604ac5dee13fa65d7815551e8b')
}

@lru_cache(maxsize=2)
def source(name):
    file,size,*_,sha=PROFILES[name]
    path=ASSETS/file
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError(f'{name}: flame artwork changed; re-register')
    with Image.open(path) as im:
        if im.size!=size:raise ValueError(f'{name}: flame artwork size changed')
        return im.convert('RGBA')

@lru_cache(maxsize=72)
def pose(name,phase):
    im=source(name)
    _,(w,h),cx,base,radius,_=PROFILES[name]
    sway=3.1*sin(tau*phase/36)+1.2*sin(tau*phase/12+.4)
    def inverse(x,y):
        # Freeze wick, dish and all pixels outside the reviewed flame region.
        z=max(0.,1-abs(x-cx)/radius)
        q=max(0.,1-y/base)
        return x-sway*z*z*q*q,y
    x0=cx-radius;x1=cx+radius
    xs=list(range(x0,x1,4))+[x1]
    ys=list(range(0,base,4))+[base]
    mesh=[];min_area=1.
    for y,Y in zip(ys,ys[1:]):
        for x,X in zip(xs,xs[1:]):
            a,b,c,d=[inverse(u,v) for u,v in ((x,y),(x,Y),(X,Y),(X,y))]
            min_area=min(min_area,(c[0]-b[0])/(X-x),(d[0]-a[0])/(X-x))
            mesh.append(((x,y,X,Y),a+b+c+d))
    if min_area<.75:raise ValueError(f'{name}: invalid flame deformation')
    warped=im.transform(im.size,Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    result=im.copy();result.paste(warped.crop((x0,0,x1,base)),(x0,0))
    return result,min_area

@lru_cache(maxsize=96)
def _sprite(name,height,facing,phase):
    im,_=pose(name,phase)
    im=im.resize((max(1,round(im.width*height/im.height)),height),Image.Resampling.LANCZOS)
    return ImageOps.mirror(im) if facing=='left' else im

def sprite(name,height,facing,t):
    return _sprite(name,height,facing,round(t*24)%36)
