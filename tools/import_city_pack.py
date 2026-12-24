"""Stage the reviewed V0.4.10 original urban sheets without overwriting art."""
from pathlib import Path
import argparse,sys
from PIL import Image, ImageOps
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from cartoon.catalog.asset_registry import AssetRegistry
from tools.import_asset_sheet import extract_cutout
PACKS={
 'city_a':('bg_city_street','bg_school_playground','bg_modern_house_exterior','bg_modern_house_living'),
 'city_b':('bg_modern_kitchen','bg_bedroom_kids','bg_hospital_room','bg_shop_grocery'),
 'family':('char_teen_boy','char_teen_girl','char_father_modern','char_mother_modern','char_uncle_modern','char_aunt_modern'),
 'vehicles':('veh_car_sedan','veh_car_suv','veh_bus_school','veh_truck_highway','veh_auto_rickshaw','veh_motorcycle'),
}
def stage(sources,reg=None):
    reg=reg or AssetRegistry()
    pending=[]
    for pack,path in sources.items():
        with Image.open(path) as im:
            im.load()
            bg=pack.startswith('city')
            expected=(1672,941) if bg else (1536,1024)
            if im.size!=expected:raise ValueError(f'{pack}: unreviewed source dimensions')
            for j,name in enumerate(PACKS[pack]):
                e=reg.entry(name);dest=reg.safe_path(e['file'])
                if e['status']!='planned' or dest.exists():raise FileExistsError(f'{name}: cannot overwrite installed art')
                cols=2 if bg else 3;x,y=j%cols,j//cols
                # Distinct vehicle boundaries measured from the alpha components.
                if pack=='vehicles':
                    xs=(0,497,1005,1536) if y==0 else (0,539,1018,1536)
                else:xs=tuple(round(i*im.width/cols) for i in range(cols+1))
                ys=(0,round(im.height/2),im.height)
                tile=im.crop((xs[x],ys[y],xs[x+1],ys[y+1]))
                if bg:tile=ImageOps.fit(tile.crop((3,3,tile.width-3,tile.height-3)).convert('RGB'),(832,468),Image.Resampling.LANCZOS)
                else:tile=extract_cutout(tile)
                pending.append((name,dest,tile))
    for name,dest,tile in pending:
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.suffix=='.jpg':tile.save(dest,quality=88,optimize=True,subsampling=0)
        else:tile.save(dest,optimize=True)
        print(name,tile.size,dest.stat().st_size)
    return [p[0] for p in pending]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in PACKS:p.add_argument('--'+name.replace('_','-'),type=Path,required=True)
    a=p.parse_args();stage(vars(a))
