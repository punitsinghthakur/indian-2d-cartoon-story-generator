"""Original seated rabbit: compact ear twitch and grounded squash-and-hop.

Single-view silhouette mesh, not a four-leg walking rig. Hop stays in place;
the scene renderer lifts the sprite from its stable ground anchor.
"""
from cartoon.paths import PROJECT_ROOT
import math, hashlib
from pathlib import Path
from functools import lru_cache
from PIL import Image,ImageDraw
from cartoon.rigs.animation import smooth
from cartoon.rigs.rigging import PAD,alpha_connected_fraction

FILE='animals/wild/ani_rabbit.png'
SIZE=(342,371)
SEED=(194,248)
ART_SHA256='a3f124e251c61f4de700c6bb1fcf0637a8077aeca4f5a094d93f0d36c67cb362'

@lru_cache(maxsize=1)
def source():
    path=PROJECT_ROOT/'assets'/FILE
    if hashlib.sha256(path.read_bytes()).hexdigest()!=ART_SHA256:raise ValueError('Rabbit art changed; re-register') 
    with Image.open(path) as im:out=im.convert('RGBA')
    if out.size!=SIZE:raise ValueError('Rabbit size changed')
    return out

def hop_height(phase,amount):
    # Grounded first/last 20%; a parabolic flight crest in between.
    q=phase%1
    if q<.20 or q>.80:return 0.
    z=(q-.20)/.60
    return .16*4*z*(1-z)*amount

@lru_cache(maxsize=80)
def pose_source(action,q,amt):
    if action not in ('idle','jump'):raise ValueError('Rabbit only supports idle and stationary jump')
    phase=q/36;amount=amt/12
    w,h=SIZE;ow,oh=w+2*PAD,h+2*PAD
    canvas=Image.new('RGBA',(ow,oh));canvas.alpha_composite(source(),(PAD,PAD))
    # Tiny ear twitch in place and mild vertical compression before takeoff.
    scale=1.
    if action=='jump':
        compress=.045*(1-math.cos(math.tau*phase/.20))/2 if phase<.20 else .035*(1-math.cos(math.tau*(phase-.80)/.20))/2 if phase>.80 else -.025*math.sin(math.pi*(phase-.20)/.60)
        scale=1-compress*amount
    def inv(x,y):
        X,Y=x-PAD,y-PAD
        twitch=3.8*math.sin(math.tau*phase)*smooth((145-Y)/130)
        return x-twitch,y+(h-Y)*(1-1/scale)
    xs=list(range(0,ow,12))+[ow];ys=list(range(0,oh,12))+[oh]
    points={(x,y):inv(x,y) for x in xs for y in ys};mesh=[];area=1.
    for y,Y in zip(ys,ys[1:]):
        for x,X in zip(xs,xs[1:]):
            a,b,c,d=[points[k] for k in ((x,y),(x,Y),(X,Y),(X,y))]
            det=((b[1]-a[1])*(d[0]-a[0])-(b[0]-a[0])*(d[1]-a[1]))/((X-x)*(Y-y))
            area=min(area,det);mesh.append(((x,y,X,Y),a+b+c+d))
    if area<.5:raise ValueError('Rabbit mesh folding')
    image=canvas.transform(canvas.size,Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    conn=alpha_connected_fraction(image,SEED)
    if conn<.9975:raise ValueError(f'Disconnected rabbit silhouette {conn:.6f}')
    return image,area,conn
