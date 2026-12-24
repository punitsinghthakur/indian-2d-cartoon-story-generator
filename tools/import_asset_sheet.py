"""Technical extraction of approved original-art sheets: no art generation or rigging.

An artist must first verify grid order and inspect every output. This command
never marks registry entries approved. Input source PNG sheets are not required
at runtime; the extracted deliverables are committed separately.
"""
import argparse
import sys
from pathlib import Path
from PIL import Image, ImageOps, ImageFilter
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cartoon.catalog.asset_registry import AssetRegistry

PACKS = {
    'rural': (2, 2, ['bg_pakka_house_veranda','bg_farm_field','bg_hut_interior','bg_village_market']),
    'family': (3, 2, ['char_kid_boy','char_kid_girl','char_father_village','char_grandmother','char_vegetable_seller','char_teacher_female']),
    'animals': (3, 2, ['ani_dog','ani_cat','ani_buffalo','ani_goat','ani_sheep','ani_donkey']),
    'props': (3, 2, ['prop_matka','prop_bucket_well','prop_fruits_basket','prop_charpai','prop_food_thali','prop_farming_hoe']),
}

def extract_cutout(tile):
    """Reject opaque tiles, clipped components, or empty sprites; retain soft alpha."""
    im=tile.convert('RGBA')
    a=im.getchannel('A'); lo,hi=a.getextrema()
    if lo!=0 or hi<220:raise ValueError('Sprite sheet must contain a real alpha channel')
    # Ignore negligible alpha dust when checking clipping and estimating bounds.
    mask=a.point(lambda x:255 if x>=24 else 0)
    box=mask.getbbox()
    if not box:raise ValueError('Empty sprite')
    l,t,r,b=box
    if min(l,t,im.width-r,im.height-b)<2:
        raise ValueError(f'Sprite touches an adjacent cell / clipped: {box} in {im.size}')
    if (r-l)<32 or (b-t)<32:raise ValueError('Sprite smaller than 32 pixels')
    crop=im.crop((max(0,l-2),max(0,t-2),min(im.width,r+2),min(im.height,b+2)))
    # Keep transparent padding for resampling, but avoid excessive anchoring space.
    sprite=ImageOps.expand(crop,border=2,fill=(0,0,0,0))
    if sprite.height>720 or sprite.width>900:sprite.thumbnail((900,720),Image.Resampling.LANCZOS)
    return sprite

def extract(pack,source,overwrite=False):
    cols,rows,ids=PACKS[pack];reg=AssetRegistry()
    with Image.open(source) as im:
        im.load(); prepared=[]
        for k,name in enumerate(ids):
            x,y=k%cols,k//cols
            edges_y=[round(j*im.height/rows) for j in range(rows+1)]
            if pack=='animals':edges_y[1]=round(im.height*.456)
            tile=im.crop((round(x*im.width/cols),edges_y[y],round((x+1)*im.width/cols),edges_y[y+1]))
            if pack=='props':
                # This source has a faint sheet-grid and semitransparent matte;
                # exclude grid edges and threshold only the alpha, not art RGB.
                tile=tile.crop((10,10,tile.width-10,tile.height-10)).convert('RGBA')
                # Only this particular sheet needed matte extraction. Find the
                # largest connected foreground at the low-alpha edge, then keep
                # nearby antialiasing. Reject clipping after extraction.
                from scipy.ndimage import label
                a=np.asarray(tile.getchannel('A'))
                labels,n=label(a>163)
                if not n:raise ValueError('No connected foreground')
                counts=np.bincount(labels.ravel());counts[0]=0
                component=Image.fromarray(np.uint8(labels==counts.argmax())*255).filter(ImageFilter.MaxFilter(5))
                normalized=tile.getchannel('A').point(lambda a: max(0,min(255,round((a-155)*255/75))))
                tile.putalpha(Image.fromarray(np.minimum(np.asarray(normalized),np.asarray(component))))
            entry=reg.entry(name);dest=reg.safe_path(entry['file'])
            if dest.exists() and not overwrite:raise FileExistsError(f'{dest} already exists (use --overwrite after review)')
            if entry['type']=='background':
                # Tiny inset excludes possible sheet seam; aspect-ratio crop retains scene.
                tile=tile.crop((2,2,tile.width-2,tile.height-2)).convert('RGB')
                tile=ImageOps.fit(tile,(832,468),method=Image.Resampling.LANCZOS)
            else:tile=extract_cutout(tile)
            prepared.append((name,dest,tile))
        for name,dest,tile in prepared:
            dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.suffix=='.jpg':tile.save(dest,quality=88,optimize=True,subsampling=0)
            else:tile.save(dest,optimize=True)
            print(f'{name}: {tile.width}x{tile.height} {dest.stat().st_size} bytes (review required)')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pack',choices=PACKS);p.add_argument('source',type=Path);p.add_argument('--overwrite',action='store_true');a=p.parse_args();extract(a.pack,a.source,a.overwrite)
