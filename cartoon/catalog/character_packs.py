"""Data-only registration of new front/side/back characters (V0.4.20).

Each assets/character_packs/<id>/ folder holds front.png, side.png, back.png
and pack.json with measured points. Approved packs join the same tables the
built-in turnaround cast uses, so walking, lip sync, blinking and fear work
without editing Python. Create packs with tools/add_character.py.
"""
from cartoon.paths import PROJECT_ROOT
from pathlib import Path
import json,re
ROOT=PROJECT_ROOT/'assets'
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
    if pack.get('status') not in ('draft','approved') or pack.get('gender') not in ('male','female'):
        raise ValueError(f"{pack['id']}: invalid status or gender")
    if 'voice_style' in pack:
        from cartoon.voice.voice_styles import check
        check(pack['voice_style'])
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
    from cartoon.views import character_views as cv; from cartoon.rigs import village_turnaround_rigs as vt; from cartoon.views import view_faces as vf; from cartoon.views import view_eyes as ve
    name=pack['id'];r=rows(pack)
    if name in cv.PROFILES and name not in INSTALLED:raise ValueError(f'{name}: already registered')
    cv.PROFILES[name]=r['profile'];vt.RIGS[name]=r['rig'];vf.FRONT[name]=r['front'];vf.SIDE[name]=r['side'];ve.EYES[name]=r['eyes'];vf.CHIN_BACK[name]=r['chin_back'];INSTALLED[name]=pack

INSTALLED={}
def load_approved(root=ROOT):
    for path in sorted((Path(root)/FOLDER).glob('*/pack.json')):
        pack=read(path)
        if pack.get('status')=='approved' and pack['id'] not in INSTALLED:
            validate_geometry(pack);install(pack)
    return INSTALLED


def validate_geometry(pack):
    """Reject malformed coordinates before renderer caches or image operations."""
    import math
    def numeric(n):return isinstance(n,(int,float)) and not isinstance(n,bool) and math.isfinite(n)
    def point(p,w,h):
        if not isinstance(p,(list,tuple)) or len(p)!=2 or not all(numeric(n) for n in p) or not (0<=p[0]<=w and 0<=p[1]<=h):
            raise ValueError(f'Point out of artwork: {p}')
    for v in VIEWS:
        w,h=pack['views'][v]['size']
        if not all(isinstance(n,int) and 0<n<=2000 for n in (w,h)):raise ValueError(f'{v}: invalid dimensions')
        if v=='back':
            if not numeric(pack['chin_back']) or not 0<pack['chin_back']<h:raise ValueError('Invalid back chin')
            continue
        f=pack['face'][v]
        for key in ('c',) if v=='front' else ('corner','upper','closed','open'):point(f[key],w,h)
        for key in ('erase','stache'):
            if key in f and f[key] is not None:
                if len(f[key])<3:raise ValueError(f'{v}: invalid {key} polygon')
                for p in f[key]:point(p,w,h)
        if not numeric(f['chin']) or not 0<f['chin']<h:raise ValueError(f'{v}: invalid chin')
        box=f['box']
        if len(box)!=4 or not all(numeric(n) for n in box) or not (-w*.25<=box[0]<box[2]<=w*1.25 and -h*.25<=box[1]<box[3]<=h*1.25):
            raise ValueError(f'{v}: invalid face crop')
        if v=='front' and not all(numeric(f[k]) and 0<f[k]<w for k in ('w','h')):raise ValueError('Invalid mouth dimensions')
        if len(pack['eyes'][v])!=(2 if v=='front' else 1):raise ValueError(f'{v}: wrong number of eyes')
        for e,b in pack['eyes'][v]:
            if len(e)!=4 or not all(numeric(n) for n in e) or not(0<e[2]<w/2 and 0<e[3]<h/2):raise ValueError(f'{v}: invalid eye ellipse')
            point(e[:2],w,h)
            if len(b)!=4 or not all(numeric(n) for n in b) or not(0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h):raise ValueError(f'{v}: invalid brow')
    w,h=pack['views']['side']['size'];r=pack['rig']
    for key in ('arm','leg'):
        if r[key] is None and key=='leg':continue
        if len(r[key])!=3:raise ValueError(f'Invalid {key} chain')
        for p in r[key]:point(p,w,h)
        if any(math.dist(a,b)<2 for a,b in zip(r[key],r[key][1:])):raise ValueError(f'Degenerate {key} chain')
    for key in ('poly','near'):
        if len(r[key])<3:raise ValueError(f'Invalid {key} polygon')
        for p in r[key]:point(p,w,h)
    point(r['neck'],w,h)
    for key in ('hem','shoe','cuff','lift'):
        if not numeric(r[key]) or not 0<r[key]<=h:raise ValueError(f'Invalid rig {key}')
    for key in ('anchor','stride'):
        if not numeric(r[key]) or not 0<r[key]<=w:raise ValueError(f'Invalid rig {key}')
    if len(r['depth'])!=4 or not all(numeric(n) and 0<n<=h for n in r['depth']):raise ValueError('Invalid depth parameters')
