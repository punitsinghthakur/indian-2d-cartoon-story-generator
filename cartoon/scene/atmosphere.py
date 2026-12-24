"""Deterministic low-memory 2D scene lighting and atmospheric layers."""
import math
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from cartoon.catalog.asset_registry import PROCEDURAL_EFFECTS
from cartoon.scene.living_effects import LIVING_EFFECTS,living_effect

WEATHER_EFFECTS={"rain":"vfx_rain","fog":"vfx_heavy_fog_scroll","snow":"vfx_snow"}

@lru_cache(maxsize=8)
def vignette(size):
    w,h=size
    y,x=np.ogrid[-1:1:complex(h),-1:1:complex(w)]
    mask=np.clip((x*x+y*y-.32)/1.4,0,1)
    return Image.fromarray(np.uint8(mask*170),"L")

@lru_cache(maxsize=8)
def fog_texture(size):
    w,h=size;rng=np.random.default_rng(417)
    low=np.uint8(rng.uniform(0,180,(16,32)))
    # Wrap the noise horizontally before enlarging: the scrolling layer then
    # joins itself without a vertical line crossing the picture.
    low=np.concatenate([low[:,-4:],low,low[:,:4]],1);edge=round(w/8)
    tex=Image.fromarray(low,"L").resize((w+2*edge,h),Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(max(2,w/90)))
    return np.asarray(tex,dtype=np.uint8)[:,edge:edge+w]

@lru_cache(maxsize=4)
def particles(n):
    return np.random.default_rng(110).random((n,4))

def grade(canvas,settings):
    time=settings.get("timeOfDay","day")
    theme=settings.get("theme","normal")
    if time=="evening":canvas=Image.blend(canvas,Image.new("RGBA",canvas.size,(231,125,58,255)),.17)
    elif time=="night":
        a=np.asarray(canvas,dtype=np.float32).copy();a[:,:,:3]*=np.array([.43,.52,.78]);a[:,:,2]+=13
        canvas=Image.fromarray(np.uint8(np.clip(a,0,255)),"RGBA")
    if theme=="horror":canvas=Image.blend(canvas,Image.new("RGBA",canvas.size,(28,44,57,255)),.14)
    elif theme=="magical":canvas=Image.blend(canvas,Image.new("RGBA",canvas.size,(164,120,210,255)),.11)
    return canvas

def apply_effect(canvas,name,t,intensity=.6):
    if name not in PROCEDURAL_EFFECTS:raise ValueError(f"Unsupported procedural effect {name}")
    w,h=canvas.size;strength=max(0,min(1,float(intensity)))
    if strength==0:return canvas
    if name in LIVING_EFFECTS:return living_effect(canvas,name,t,strength)
    overlay=Image.new("RGBA",(w,h));d=ImageDraw.Draw(overlay)
    if name=="vfx_rain":
        n=round(95+190*strength)
        for x,y,vel,length in particles(n):
            px=(x*w+t*(110+100*vel))%w;py=(y*h+t*(400+240*vel))%h
            line=max(4,round(h*(.026+.03*length)))
            d.line((px,py,px-6*h/540,py-line),fill=(199,230,249,round(120*strength)),width=max(1,round(h/540)))
    elif name=="vfx_snow":
        for x,y,vel,r in particles(round(80+100*strength)):
            px=(x*w+math.sin(t+vel*8)*20)%w;py=(y*h+t*(30+30*vel))%h
            rr=max(1,round((1+3*r)*h/540));d.ellipse((px-rr,py-rr,px+rr,py+rr),fill=(248,252,255,round(195*strength)))
    elif name=="vfx_heavy_fog_scroll":
        tex=np.roll(fog_texture((w,h)),round(t*23)%w,axis=1)
        alpha=Image.fromarray(np.uint8(tex*strength),"L");overlay=Image.new("RGBA",(w,h),(216,224,224,0));overlay.putalpha(alpha)
    elif name=="vfx_lightning_flash":
        # Short deterministic flash, max alpha below full white.
        flash=max(0,1-abs((t%4.6)-1.4)/.09)
        if flash<=0:return canvas
        overlay=Image.new("RGBA",(w,h),(224,235,255,round(155*strength*flash)))
    elif name=="vfx_vignette_dark":
        overlay=Image.new("RGBA",(w,h),(0,0,0,0));overlay.putalpha(vignette((w,h)).point(lambda v:round(v*strength)))
    return Image.alpha_composite(canvas,overlay)

def effect_strength(item,t,duration):
    strength=item.get("intensity",.6)
    if "window" not in item:return strength
    start,end=item["window"];p=t/max(.001,duration)
    if p<=start or p>=end:return 0.
    # Smooth small entry/exit ramps, no frame discontinuities.
    ramp=min(.055,(end-start)*.22)
    q=min(1.,(p-start)/ramp,(end-p)/ramp)
    return strength*q*q*(3-2*q)

def apply_item(canvas,item,scene,t,reg):
    name=reg.entry(item["asset"])["id"];strength=effect_strength(item,t,scene["duration"])
    if strength<=0:return canvas
    if "region" not in item:return apply_effect(canvas,name,t,strength)
    x,y,rw,rh=item["region"];w,h=canvas.size
    l,top=round(x*w),round(y*h);right,bottom=round((x+rw)*w),round((y+rh)*h)
    if right<=l or bottom<=top:return canvas
    bounds=(l,top,right,bottom)
    crop=canvas.crop(bounds);result=apply_effect(crop,name,t,strength)
    out=canvas.copy();out.paste(result,(l,top));return out

def effect_items(scene,reg):
    settings=scene.get("atmosphere",{});explicit=scene.get("effects",[])
    rows=[{"asset":item} if isinstance(item,str) else item for item in explicit]
    ids={reg.entry(item["asset"])["id"] for item in rows}
    implicit={}
    weather=WEATHER_EFFECTS.get(settings.get("weather","clear"))
    if weather and weather not in ids:implicit[weather]=.65
    if settings.get("theme")=="horror" and "vfx_vignette_dark" not in ids:implicit["vfx_vignette_dark"]=.65
    return [{"asset":n,"intensity":s} for n,s in implicit.items()]+rows

def world_effects(canvas,scene,t,reg):
    # World-space particles are composited before all people/animals.
    if not scene.get("effects"):return canvas
    for item in effect_items(scene,reg):
        if item.get("layer","front")=="behind":canvas=apply_item(canvas,item,scene,t,reg)
    return canvas

def scene_atmosphere(canvas,scene,t,reg):
    settings=scene.get("atmosphere",{});explicit=scene.get("effects",[])
    if not settings and not explicit:return canvas
    canvas=grade(canvas,settings)
    for item in effect_items(scene,reg):
        if item.get("layer","front")=="front":canvas=apply_item(canvas,item,scene,t,reg)
    return canvas
