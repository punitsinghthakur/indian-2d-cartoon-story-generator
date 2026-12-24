"""Measured, bounded single-view four-leg gait for original domestic animal art."""
from cartoon.paths import PROJECT_ROOT
import math, hashlib
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageChops,ImageFilter
from cartoon.rigs.animation import smooth
from cartoon.rigs.expansion_rig_profiles import WILDLIFE,WILDLIFE_SHA256
from cartoon.rigs.rigging import PAD,alpha_connected_fraction

ASSETS=PROJECT_ROOT/'assets'
# feet: source x, start of leg, ground/paw y. Diagonal pairs alternate.
# All coordinates measured on approved PNGs, not inferred from image dimensions.
PROFILES={
 'ani_cat':((453,418),((72,258,398),(173,278,395),(271,271,405),(316,282,393)),(215,230),17),
 'ani_sheep':((456,460),((53,315,440),(130,322,428),(216,321,449),(275,321,438)),(200,225),15),
 'ani_goat':((429,502),((30,340,480),(116,338,471),(201,336,490),(266,338,481)),(195,285),20),
 'ani_buffalo':((511,449),((73,305,424),(171,311,416),(260,306,438),(334,303,423)),(210,250),19),
 'ani_donkey':((470,525),((70,351,511),(150,362,495),(254,352,521),(304,350,509)),(215,300),18),
 'ani_dog':((430,452),((37,281,440),(154,282,427),(263,285,450),(322,281,434)),(210,220),20),
}
ART_SHA256={'ani_cat': '604ef8630811f7665dce820c3b7f4f1cf9ca70ec7245100816f270466fa38518', 'ani_sheep': 'b52e2f72fd98cf8a448ecdf76c4619150b80f97d7fe410cc16394daec769538c', 'ani_goat': 'bd83a82264e9f28ed5683d1812f6187634ac12533192f03bb3a218cec630eee1', 'ani_buffalo': 'e879b70dba429bfc462213090e83944b7c76d5869c7f4e980f3afda1eeccc47c', 'ani_donkey': '7b086d8114bb1f6fda8b0c145a19481d9af13ca15f33d2ce9ccc6e78515c3659', 'ani_dog': '8c490ff675715e44fe47b8c5ac579e2f7a3ae3d50cb6d8a915ceebf332eb0b5a'}
ALL_PROFILES={**PROFILES,**WILDLIFE}
ART_SHA256.update(WILDLIFE_SHA256)
def file(name):return f'animals/{"wild" if name in WILDLIFE else "domestic"}/{name}.png'

@lru_cache(maxsize=6)
def source(name):
 p=ASSETS/file(name)
 if hashlib.sha256(p.read_bytes()).hexdigest()!=ART_SHA256[name]:raise ValueError(f'{name}: artwork changed, gait needs re-registration')
 with Image.open(p) as im:out=im.convert('RGBA')
 if out.size!=ALL_PROFILES[name][0]:raise ValueError(f'{name}: dimensions changed')
 return out

def foot_offsets(name,phase,amount):
 stride=ALL_PROFILES[name][3];moves=[]
 for offset in (0,.5,.5,0):
  q=(phase+offset)%1
  if q<.62:dx=stride*(.5-q/.62);dy=0.
  else:
   z=(q-.62)/.38;dx=stride*(-.5+smooth(z));dy=-stride*.7*math.sin(math.pi*z)
  moves.append((dx*amount,dy*amount))
 return moves

@lru_cache(maxsize=160)
def pose_source(name,action,phase_idx,amount_idx):
 if action not in ('idle','walk'):raise ValueError(f'{name}: unsupported action {action}')
 orig=source(name);(w,h),feet,seed,stride=ALL_PROFILES[name];phase=phase_idx/36;amount=amount_idx/12
 ow,oh=w+2*PAD,h+2*PAD;canvas=Image.new('RGBA',(ow,oh));canvas.alpha_composite(orig,(PAD,PAD))
 moves=foot_offsets(name,phase,amount) if action=='walk' else [(0,0)]*4
 def inv(x,y):
  X,Y=x-PAD,y-PAD
  # Smooth compact influence bands surround each measured lower leg instead
  # of shifting the entire image. Hips and body remain fixed during walking.
  weights=[]
  for i,(fx,top,ground) in enumerate(feet):
   near=min([abs(fx-f[0]) for k,f in enumerate(feet) if i!=k])
   band=max(25,near*.76)
   weights.append(smooth(1-abs(X-fx)/band)*smooth((Y-top)/max(1,ground-top)))
  scale=max(1,sum(weights));dx=sum(k*m[0] for k,m in zip(weights,moves))/scale;dy=sum(k*m[1] for k,m in zip(weights,moves))/scale
  # Tiny upper-body breathing, tapering to zero at the planted legs.
  breathe=1.5*math.sin(math.tau*phase)*smooth((min(f[1] for f in feet)-Y)/100)
  return x-dx,y-dy-breathe
 xs=list(range(0,ow,12))+[ow];ys=list(range(0,oh,12))+[oh];coords={(x,y):inv(x,y) for y in ys for x in xs};mesh=[];area=1.
 for y,Y in zip(ys,ys[1:]):
  for x,X in zip(xs,xs[1:]):
   a,b,c,d=[coords[q] for q in ((x,y),(x,Y),(X,Y),(X,y))]
   det1=((b[1]-a[1])*(d[0]-a[0])-(b[0]-a[0])*(d[1]-a[1]))/((X-x)*(Y-y))
   det2=((c[1]-d[1])*(c[0]-b[0])-(c[0]-d[0])*(c[1]-b[1]))/((X-x)*(Y-y))
   area=min(area,det1,det2);mesh.append(((x,y,X,Y),a+b+c+d))
 if area<.30:raise ValueError(f'{name}: animal mesh foldover {area}')
 im=canvas.transform(canvas.size,Image.Transform.MESH,mesh,resample=Image.Resampling.BILINEAR)
 mask=im.getchannel('A').point(lambda x:255 if x>=128 else 0);total=mask.histogram()[255]
 ImageDraw.floodfill(mask,(seed[0]+PAD,seed[1]+PAD),128,thresh=0)
 connected=mask.histogram()[128]/total
 if connected<.9975:raise ValueError(f'{name}: disconnected animal alpha {connected}')
 if connected<1:
  keep=mask.point(lambda v:255 if v==128 else 0).filter(ImageFilter.MaxFilter(5));im.putalpha(ImageChops.multiply(im.getchannel('A'),keep))
 return im,area,connected

@lru_cache(maxsize=240)
def animal_sprite(name,height,facing,action,phase_idx,amount_idx):
 im,_,_=pose_source(name,action,phase_idx,amount_idx);w,h=ALL_PROFILES[name][0];s=height/h
 out=im.resize((round(im.width*s),round(im.height*s)),Image.Resampling.LANCZOS);ax=round((PAD+w*.5)*s);ay=round((PAD+h)*s)
 if facing=='left':out=ImageOps.mirror(out);ax=out.width-ax
 return out,ax,ay
