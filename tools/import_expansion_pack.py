"""Stage V0.4.5 source sheets without approving or overwriting existing art."""
import argparse
import sys
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cartoon.catalog.asset_registry import AssetRegistry
from tools.import_asset_sheet import extract_cutout

EXPANSION_PACKS = {
    'locations': (2, 2, ['bg_village_pond_ghat','bg_school_classroom','bg_forest_clearing','bg_temple_exterior']),
    'people': (3, 2, ['char_school_boy','char_school_girl','char_shopkeeper','char_milkman','char_teacher_male','char_pandit_pujari']),
    'wildlife': (3, 2, ['ani_lion','ani_elephant','ani_monkey','ani_rabbit','ani_deer','ani_fox']),
    'schoolprops': (3, 2, ['prop_books_bag','prop_water_bottle','prop_chair','prop_table','prop_letter_envelope','prop_old_lantern']),
}

def extract_pack(pack, source, registry=None):
    reg = registry or AssetRegistry()
    cols, rows, ids = EXPANSION_PACKS[pack]
    prepared = []
    with Image.open(source) as im:
        im.load()
        for k, asset_id in enumerate(ids):
            entry = reg.entry(asset_id)
            dest = reg.safe_path(entry['file'])
            if entry['status'] != 'planned' or dest.exists():
                raise FileExistsError(f'{asset_id}: existing or approved artwork cannot be overwritten')
            x, y = k % cols, k // cols
            tile = im.crop((round(x * im.width / cols), round(y * im.height / rows),
                            round((x+1) * im.width / cols), round((y+1) * im.height / rows)))
            if entry['type'] == 'background':
                tile = tile.crop((2,2,tile.width-2,tile.height-2)).convert('RGB')
                tile = ImageOps.fit(tile, (832,468), method=Image.Resampling.LANCZOS)
            else:
                tile = extract_cutout(tile)
            prepared.append((asset_id,dest,tile))
        # Validate whole sheet before staging the first tile.
        for asset_id,dest,tile in prepared:
            dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.suffix == '.jpg':
                tile.save(dest,quality=88,optimize=True,subsampling=0)
            else:
                tile.save(dest,optimize=True)
            print(f'{asset_id}: {tile.size}; review required')
    return [asset_id for asset_id,_,_ in prepared]

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', choices=EXPANSION_PACKS)
    parser.add_argument('source',type=Path)
    args = parser.parse_args()
    extract_pack(args.pack,args.source)
