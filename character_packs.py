"""Data-only registration of new front/side/back characters (V0.4.20).

Each assets/character_packs/<id>/ folder holds front.png, side.png, back.png
and pack.json with measured points. Approved packs join the same tables the
built-in turnaround cast uses, so walking, lip sync, blinking and fear work
without editing Python. Create packs with tools/add_character.py.
"""
from pathlib import Path
import json,re
ROOT=Path(__file__).resolve().parent/'assets'
FOLDER='character_packs'
VIEWS=('front','side','back')
ID=re.compile(r'^char_[a-z][a-z0-9_]*$')

def read(path):
    pack=json.loads(Path(path).read_text(encoding='utf-8'))
    if pack.get('schema')!=1 or not ID.fullmatch(pack.get('id','')) or pack['id']!=Path(path).parent.name:raise ValueError(f'{path}: invalid pack id/schema')
    if set(pack['views'])!=set(VIEWS):raise ValueError(f"{pack['id']}: front, side and back are required")
    for v,row in pack['views'].items():
        if row['file']!=f"{FOLDER}/{pack['id']}/{v}.png" or len(row['size'])!=2 or not re.fullmatch('[0-9a-f]{64}',row['art_sha256']):raise ValueError(f"{pack['id']}/{v}: invalid view")
    for key in ('rig','face','eyes','chin_back'):
        if key not in pack:raise ValueError(f"{pack['id']}: missing {key}")
    return pack

def tup(x):
    return tuple(tup(v) for v in x) if isinstance(x,list) else x

def rows(pack):
    """Convert JSON lists into the exact shapes used by the rig tables."""
    name=pack['id'];lists={'poly','near','erase','stache'}
    def conv(d):return {k:([tuple(p) for p in v] if k in lists else tup(v)) for k,v in d.items()}
    return {'profile':{v:(r['file'],tuple(r['size']),r['art_sha256']) for v,r in pack['views'].items()},'rig':conv(pack['rig']),
            'front':conv(pack['face']['front']),'side':conv(pack['face']['side']),'eyes':{v:[tup(e) for e in pack['eyes'][v]] for v in ('front','side')},'chin_back':pack['chin_back']}

def install(pack):
    """Join the live tables. Refuses to replace a built-in character."""
    import character_views as cv,village_turnaround_rigs as vt,view_faces as vf,view_eyes as ve
    name=pack['id'];r=rows(pack)
    if name in cv.PROFILES and name not in INSTALLED:raise ValueError(f'{name}: already registered')
    cv.PROFILES[name]=r['profile'];vt.RIGS[name]=r['rig'];vf.FRONT[name]=r['front'];vf.SIDE[name]=r['side'];ve.EYES[name]=r['eyes'];vf.CHIN_BACK[name]=r['chin_back'];INSTALLED[name]=pack

INSTALLED={}
def load_approved(root=ROOT):
    for path in sorted((Path(root)/FOLDER).glob('*/pack.json')):
        pack=read(path)
        if pack.get('status')=='approved' and pack['id'] not in INSTALLED:install(pack)
    return INSTALLED
