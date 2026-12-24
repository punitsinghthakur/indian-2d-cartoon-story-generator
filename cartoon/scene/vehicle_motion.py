"""Original side-view vehicle travel; source-pinned hub-only rotation.
No independent tire/axle, driver, suspension or collision simulation.
"""
from cartoon.paths import PROJECT_ROOT
from functools import lru_cache
from pathlib import Path
from math import tau
import hashlib
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ASSETS=PROJECT_ROOT/'assets'
# file, size, (hub center x,y, safe disk radius, rolling radius), reviewed SHA
PROFILES={
    'veh_car_sedan': ('props/vehicles/veh_car_sedan.png', (475, 233), ((104, 183, 26, 45), (391, 183, 26, 45)), '568c4825c0208204b5328c9d4c7096804aee48526484e18cb091cae6b1501393'),
    'veh_car_suv': ('props/vehicles/veh_car_suv.png', (486, 265), ((100, 207, 31, 54), (394, 207, 31, 54)), '979dbe06e8303bcac9c0bc4c696b0eff71a7f2412e1890d338f9136a0adca322'),
    'veh_bus_school': ('props/vehicles/veh_bus_school.png', (511, 271), ((123, 224, 24, 42), (429, 224, 24, 42)), 'ff1e8cde8b0ec7033716b808eb94485b2abb897a8ba40878ab0474d6a4af680c'),
    'veh_truck_highway': ('props/vehicles/veh_truck_highway.png', (511, 309), ((112, 247, 31, 56), (402, 247, 31, 56)), '0e25453f9eb955fc7b5bd76c569e3ce573cd883247b5edab3a9b010bf16b9b31'),
    'veh_auto_rickshaw': ('props/vehicles/veh_auto_rickshaw.png', (448, 329), ((81, 279, 25, 46),), '9af50c8d7b0f2a4b48f1ff2203366172832be45cc661ea92774b16bada46eac0'),
    'veh_motorcycle': ('props/vehicles/veh_motorcycle.png', (493, 338), (), '7fbc54898ad68550ecbe85f0dcd076808d5ce89e80e58a3ad2cbc7a3283c6a79'),
}

def position(item,t,duration):
    """Return normalized center, unsigned distance and facing; rest at endpoints."""
    m=item['motion']
    p=max(0.,min(1.,(t/duration-m['start'])/(m['end']-m['start'])))
    smooth=p*p*(3-2*p)
    x0=item['x'];x1=m['end_x']
    x=x0+(x1-x0)*smooth
    return x,abs(x-x0),'right' if x1>x0 else 'left'

@lru_cache(maxsize=6)
def source(name):
    file,size,_,sha=PROFILES[name]
    path=ASSETS/file
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError(f'{name}: measured vehicle artwork changed')
    with Image.open(path) as im:
        if im.size!=size:raise ValueError(f'{name}: measured vehicle dimensions changed')
        return im.convert('RGBA')

@lru_cache(maxsize=96)
def pose(name,phases):
    im=source(name);out=im.copy()
    for (cx,cy,r,_),phase in zip(PROFILES[name][2],phases):
        if not phase:continue
        box=(cx-r,cy-r,cx+r+1,cy+r+1)
        patch=im.crop(box)
        # Only rotate an opaque interior disk. Preserve the whole silhouette,
        # surrounding fender, fork and body; blend the disk boundary.
        mask=Image.new('L',patch.size)
        ImageDraw.Draw(mask).ellipse((2,2,2*r-2,2*r-2),fill=255)
        mask=mask.filter(ImageFilter.GaussianBlur(.65))
        spun=patch.rotate(-phase*5,resample=Image.Resampling.BICUBIC,center=(r+.5,r+.5))
        out.paste(spun,box[:2],mask)
    out.putalpha(im.getchannel('A'))
    return out

@lru_cache(maxsize=128)
def _sprite(name,height,facing,phases):
    im=pose(name,phases)
    im=im.resize((max(1,round(im.width*height/im.height)),height),Image.Resampling.LANCZOS)
    return ImageOps.mirror(im) if facing=='left' else im

def sprite(name,height,facing,distance_px):
    _,(_,sh),wheels,_=PROFILES[name]
    phases=tuple(round(distance_px*sh/height/r*72/tau)%72 for _,_,_,r in wheels)
    return _sprite(name,height,facing,phases)
