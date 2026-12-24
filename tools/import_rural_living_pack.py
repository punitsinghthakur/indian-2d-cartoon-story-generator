"""Crop the reviewed original V0.4.9 2x2 background sheet without overwrites."""
from pathlib import Path
from PIL import Image,ImageOps
import argparse,sys,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from cartoon.catalog.asset_registry import AssetRegistry
IDS=('bg_panchayat','bg_farm_harvest_barn','bg_village_school_ext','bg_village_kitchen')

def stage(source,reg=None):
    reg=reg or AssetRegistry()
    with Image.open(source) as im:
        im.load();w,h=im.size
        if w<1280 or h<720 or not 1.70<w/h<1.86:raise ValueError('Expected landscape 2x2 sheet')
        pending=[]
        for j,i in enumerate(IDS):
            a=reg.entry(i);path=reg.safe_path(a['file'])
            if a['status']!='planned' or path.exists():raise FileExistsError(f'{i}: installed art cannot be overwritten')
            x,y=j%2,j//2
            box=(round(w*x/2)+3,round(h*y/2)+3,round(w*(x+1)/2)-3,round(h*(y+1)/2)-3)
            tile=ImageOps.fit(im.crop(box).convert('RGB'),(832,468),Image.Resampling.LANCZOS)
            pending.append((path,tile))
        for path,tile in pending:
            path.parent.mkdir(parents=True,exist_ok=True);tile.save(path,quality=88,optimize=True,subsampling=0)
    return IDS
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('sheet',type=Path);a=p.parse_args()
    print('Staged',stage(a.sheet),'— manual visual approval required')
