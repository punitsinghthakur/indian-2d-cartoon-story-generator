"""Original CPU-only atmospheric motion for the V0.4.9 catalog.

Coordinates are local to the effect's region. No animation of character art,
random frame-to-frame changes, transparency holes, or network dependencies.
"""
import math
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFilter

LIVING_EFFECTS=frozenset({
    "vfx_fire","vfx_smoke_dust","vfx_magic_sparkles","vfx_sunrays",
    "vfx_confetti_celebration","vfx_water_splash","vfx_falling_leaves",
    "vfx_flickering_light","vfx_glitch_distortion","vfx_floating_embers",
    "vfx_ghost_aura_mist","vfx_spider_webs_corner","vfx_screen_shake",
})
DISTORTIONS=frozenset({"vfx_screen_shake","vfx_glitch_distortion"})

@lru_cache(maxsize=12)
def points(seed,count):
    return np.random.default_rng(seed).random((count,6))

@lru_cache(maxsize=10)
def glow_mask(size,x=.5,y=.5,rx=.48,ry=.48):
    w,h=size
    yy,xx=np.ogrid[0:1:complex(h),0:1:complex(w)]
    r=np.sqrt(((xx-x)/rx)**2+((yy-y)/ry)**2)
    return Image.fromarray(np.uint8(np.clip(1-r,0,1)**1.35*255),"L")

def color_glow(size,rgba,center,radii):
    layer=Image.new("RGBA",size,rgba)
    mask=glow_mask(size,*center,*radii)
    layer.putalpha(mask.point(lambda v:round(v*rgba[3]/255)))
    return layer

def star(draw,x,y,r,fill):
    draw.polygon([(x,y-r),(x+r*.22,y-r*.22),(x+r,y),(x+r*.22,y+r*.22),(x,y+r),
                  (x-r*.22,y+r*.22),(x-r,y),(x-r*.22,y-r*.22)],fill=fill)

def leaf(draw,x,y,r,ang,fill):
    def loc(u,v):
        return (x+r*(u*math.cos(ang)-v*math.sin(ang)),y+r*(u*math.sin(ang)+v*math.cos(ang)))
    p=[loc(-1,0),loc(-.50,-.42),loc(.10,-.52),loc(1,0),loc(.38,.40),loc(-.20,.42)]
    draw.polygon(p,fill=fill)
    draw.line([loc(-.82,0),loc(.78,0)],fill=(109,75,28,fill[3]),width=1)

def distort(canvas,name,t,s):
    w,h=canvas.size
    if min(w,h)<8:return canvas
    # Crop a small oversized safe margin; never reveal blank border pixels.
    margin=max(1,round(min(w,h)*.018*s));mx=min(margin,(w-2)//2);my=min(margin,(h-2)//2)
    if name=="vfx_screen_shake":
        dx=round(mx*.86*math.sin(t*25.0));dy=round(my*.70*math.sin(t*19.0+.4))
        return canvas.crop((mx+dx,my+dy,w-mx+dx,h-my+dy)).resize((w,h),Image.Resampling.BICUBIC)
    # Mild smooth band displacement (no flashes or black frames).
    out=canvas.copy();bands=9
    for j in range(bands):
        lo=round(j*h/bands);hi=round((j+1)*h/bands)
        if hi<=lo:continue
        dx=round(mx*.8*math.sin(t*5.5+j*1.9))
        strip=canvas.crop((mx+dx,lo,w-mx+dx,hi)).resize((w,hi-lo),Image.Resampling.BILINEAR)
        out.paste(strip,(0,lo))
    return out

def living_effect(canvas,name,t,intensity=.6):
    if name not in LIVING_EFFECTS:raise ValueError(f"Unimplemented effect: {name}")
    s=max(0.,min(1.,float(intensity)))
    if s==0:return canvas
    w,h=canvas.size
    if name in DISTORTIONS:return distort(canvas,name,t,s)
    # Density scales with strength, sizes with local region rather than pixels.
    unit=max(1.,min(w,h)/360);overlay=Image.new("RGBA",canvas.size)
    d=ImageDraw.Draw(overlay)
    if name=="vfx_fire":
        # Soft warm local glow and overlapping anchored, independently curved tongues.
        overlay=color_glow((w,h),(255,113,27,round(112*s)),(.50,.73),(.49,.58));d=ImageDraw.Draw(overlay)
        for j in range(9):
            x=w*(.18+j*.08);base=h*.91
            wave=math.sin(t*5+j*1.6);height=h*(.32+.24*(.5+.5*math.sin(t*3.7+j*1.3)))
            r=max(2,w*(.047+.009*math.cos(j)))
            tip=x+r*wave*.67
            outer=[(x-r,base),(x-r*.95,base-height*.24),(x-r*.51,base-height*.59),
                   (tip,base-height),(x+r*.23,base-height*.61),(x+r,base-height*.25),(x+r*.78,base)]
            d.polygon(outer,fill=(248,93,19,round(218*s)))
            d.polygon([(x-r*.46,base),(x-r*.34,base-height*.29),(x+r*.12,base-height*.62),
                       (x+r*.48,base-height*.26),(x+r*.38,base)],fill=(255,204,58,round(245*s)))
            if j%2==0:d.polygon([(x-r*.2,base),(x,base-height*.27),(x+r*.22,base)],fill=(255,244,173,round(220*s)))
    elif name in {"vfx_smoke_dust","vfx_ghost_aura_mist"}:
        ghost=name.endswith("mist");seed=420 if ghost else 217
        for x,y,vel,r,angle,phase in points(seed,28 if ghost else 21):
            p=(y+t*(.07+.055*vel))%1
            cx=w*(.5+(x-.5)*(.35+.55*p)+.09*math.sin(t+angle*6+p*4))
            cy=h*(1.02-p*1.14)
            radius=max(3,w*(.06+.10*r)*(.6+.7*p));ry=radius*(.30 if ghost else .65)
            alpha=round((54 if ghost else 66)*s*math.sin(math.pi*p))
            d.ellipse((cx-radius,cy-ry,cx+radius,cy+ry),fill=((*((174,228,218) if ghost else (140,124,112)),alpha)))
        overlay=overlay.filter(ImageFilter.GaussianBlur(max(1.,min(w,h)*.035)))
    elif name=="vfx_magic_sparkles":
        for x,y,vel,r,ang,p in points(322,round(14+25*s)):
            px=w*(x+.026*math.sin(t*1.9+ang*6));py=h*((y-t*(.035+.025*vel))%1)
            pulse=.45+.55*math.sin(math.pi*((p+t*.54)%1))**2
            rr=max(1.5,(2+5*r)*unit*pulse)
            star(d,px,py,rr,(255,241,163,round(225*s*pulse)))
    elif name=="vfx_sunrays":
        origin=(w*.12,-h*.10)
        for j in range(5):
            pulse=.82+.18*math.sin(.75*t+j)
            spread=w*(.06+.016*j);end=w*(.22+j*.20+.018*math.sin(t*.55+j))
            d.polygon([origin,(end-spread,h),(end+spread,h)],fill=(255,236,148,round(27*s*pulse)))
        overlay=overlay.filter(ImageFilter.GaussianBlur(max(1,min(w,h)*.028)))
    elif name=="vfx_confetti_celebration":
        palette=[(238,87,82),(255,201,43),(54,172,130),(79,147,232),(189,102,214)]
        for j,(x,y,vel,r,ang,p) in enumerate(points(405,round(26+36*s))):
            cy=h*((y+t*(.15+.13*vel))%1);cx=w*((x+.045*math.sin(t*1.7+ang*6))%1)
            q=max(1.4,(2+3*r)*unit);a=t*2.6+ang*6.28;vx=q*math.cos(a);vy=q*math.sin(a)
            d.polygon([(cx-vx-vy*.36,cy-vy+vx*.36),(cx+vx-vy*.36,cy+vy+vx*.36),
                       (cx+vx+vy*.36,cy+vy-vx*.36),(cx-vx+vy*.36,cy-vy-vx*.36)],fill=(*palette[j%len(palette)],round(200*s)))
    elif name=="vfx_water_splash":
        for j,(x,y,v,r,ang,p0) in enumerate(points(371,round(12+14*s))):
            p=(p0+t*(.65+.25*v))%1
            cx=w*(.5+(x-.5)*p*.83);cy=h*(.83-4*p*(1-p)*(.18+.37*r))
            rr=max(1,(1.5+1.9*ang)*unit)
            d.ellipse((cx-rr,cy-rr,cx+rr,cy+rr),fill=(182,236,250,round(224*s*math.sin(math.pi*p))))
        for j in range(3):
            p=(t*.8+j/3)%1;rx=w*(.055+.36*p);ry=h*(.012+.056*p)
            d.ellipse((w*.5-rx,h*.85-ry,w*.5+rx,h*.85+ry),outline=(218,248,255,round(174*s*(1-p))),width=max(1,round(unit*1.3)))
    elif name=="vfx_falling_leaves":
        for j,(x,y,v,r,ang,p) in enumerate(points(122,round(10+20*s))):
            py=h*((y+t*(.075+.05*v))%1);px=w*((x+.07*math.sin(t*.93+ang*6)+t*.012)%1)
            palette=[(195,125,43),(232,173,59),(119,154,68),(177,92,34)]
            leaf(d,px,py,max(2,(3+5*r)*unit),ang*6.28+math.sin(t*1.5+p*6),(*palette[j%4],round(210*s)))
    elif name=="vfx_flickering_light":
        # Gentle light variation only, no rapid strobe.
        pulse=.68+.18*math.sin(t*2.3)+.08*math.sin(t*4.1+.3)
        overlay=color_glow((w,h),(255,188,78,round(130*s*pulse)),(.5,.62),(.62,.65))
    elif name=="vfx_floating_embers":
        for x,y,v,r,ang,p in points(616,round(15+22*s)):
            py=h*(1-((y+t*(.11+.075*v))%1));px=w*((x+.065*math.sin(t*1.7+ang*6))%1)
            pulse=.4+.6*math.sin(math.pi*((p+t*.68)%1))
            rr=max(1,(1.1+2*r)*unit);d.ellipse((px-rr,py-rr,px+rr,py+rr),fill=(255,176,54,round(212*s*pulse)))
    elif name=="vfx_spider_webs_corner":
        # Static web is a deliberately stationary overlay, not a false moving asset.
        for right in (False,True):
            def pos(x,y):return ((w-x if right else x),y)
            radius=min(w*.23,h*.38);angles=[j*math.pi/12 for j in range(7)]
            for a in angles:
                d.line([pos(0,0),pos(radius*math.cos(a),radius*math.sin(a))],fill=(220,222,212,round(157*s)),width=max(1,round(unit)))
            for f in (.25,.48,.72,1):
                pts=[pos(radius*f*math.cos(a),radius*f*math.sin(a)) for a in angles]
                d.line(pts,fill=(222,226,215,round(143*s)),width=max(1,round(unit)))
    return Image.alpha_composite(canvas,overlay)
