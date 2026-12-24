"""Stage original mythology/royalty/religious art sheets for manual review.

Strict cell boundaries and existing-art protection. The only image operations
are production cropping, alpha validation and environment plate resizing.
"""
import argparse
import sys
from pathlib import Path
from PIL import Image,ImageOps

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cartoon.catalog.asset_registry import AssetRegistry
from tools.import_asset_sheet import extract_cutout

MYTH_PACKS={
 'locations':(2,2,['bg_royal_palace_exterior','bg_royal_court','bg_temple_garbhagriha','bg_gurukul_ashram']),
 'extra_locations':(2,2,['bg_heaven_swarg','bg_river_ghat_aarti','bg_jagannath_sanctum','bg_royal_garden']),
 'royalty':(3,2,['char_king','char_queen','char_prince','char_princess','char_minister','char_sage_rishi']),
 'deities':(3,2,['char_lord_ram','char_goddess_sita','char_lord_krishna','char_lord_hanuman','char_lord_shiva','char_lord_ganesha']),
 'devotional':(3,2,['char_lord_jagannath','char_lord_balabhadra','char_goddess_subhadra','char_lord_vishnu','char_goddess_lakshmi','char_goddess_parvati']),
 'ritualprops':(3,2,['prop_clay_diya','prop_puja_thali','prop_kalash','prop_conch_shankh','prop_musical_flute','prop_scripture_book']),
}
FIXED_ICONS={'char_lord_jagannath','char_lord_balabhadra','char_goddess_subhadra'}
# These are authentic icon-shaped stills; do not apply breathing to wooden art.

def validated_edges(size,count,edges):
    if edges is None:return [round(k*size/count) for k in range(count+1)]
    if len(edges)!=count+1 or edges[0]!=0 or edges[-1]!=size or any(b-a<32 for a,b in zip(edges,edges[1:])):
        raise ValueError('Invalid measured grid edges')
    return edges

def extract_pack(pack,source,reg=None,x_edges=None,y_edges=None):
    reg=reg or AssetRegistry()
    cols,rows,ids=MYTH_PACKS[pack];prepared=[]
    with Image.open(source) as im:
        im.load()
        xs=validated_edges(im.width,cols,x_edges);ys=validated_edges(im.height,rows,y_edges)
        for k,name in enumerate(ids):
            a=reg.entry(name);dest=reg.safe_path(a['file'])
            if a['status']!='planned' or dest.exists():raise FileExistsError(f'{name}: installed/approved art cannot be overwritten')
            i,j=k%cols,k//cols;tile=im.crop((xs[i],ys[j],xs[i+1],ys[j+1]))
            if a['type']=='background':
                tile=ImageOps.fit(tile.crop((2,2,tile.width-2,tile.height-2)).convert('RGB'),(832,468),method=Image.Resampling.LANCZOS)
            else:
                tile=extract_cutout(tile)
            prepared.append((name,dest,tile))
        # Validate every cell before writing the first file; approval separate.
        for name,dest,tile in prepared:
            dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.suffix.lower()=='.jpg':tile.save(dest,quality=88,optimize=True,subsampling=0)
            else:tile.save(dest,optimize=True)
            print(f'{name}: {tile.size} — visual review required')
    return [name for name,_,_ in prepared]

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack',choices=MYTH_PACKS)
    p.add_argument('source',type=Path)
    p.add_argument('--x-edges',type=int,nargs='+')
    p.add_argument('--y-edges',type=int,nargs='+')
    a=p.parse_args()
    extract_pack(a.pack,a.source,x_edges=a.x_edges,y_edges=a.y_edges)
