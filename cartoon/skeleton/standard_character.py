"""V0.5.0 standardized layered character format (schema standard_character/1).

A standardized character is a folder of transparent PNG body parts drawn in
one fixed rest pose. Every part of one view shares the same canvas and is
already placed where it belongs, like layers exported from a layered file.
Nothing here guesses at art: it only reads and validates the folder. Joint
inference lives in auto_rig.py, animation in skeleton_rig.py.

Side labels:
  side view   near / far      camera-near and camera-far limb (faces right)
  front/back  left / right    LEFT/RIGHT OF THE IMAGE, not anatomical sides
"""
from pathlib import Path
import hashlib, json, re
import numpy as np
from PIL import Image

SCHEMA = 'standard_character/1'
FOLDER = 'rig_characters'
ID = re.compile(r'^char_[a-z][a-z0-9_]*$')
VIEWS = ('side', 'front', 'back')
BODY_TYPES = ('legs', 'long_garment')
SIDES = {'side': ('near', 'far'), 'front': ('left', 'right'), 'back': ('left', 'right')}
ARM = ('upper_arm', 'forearm', 'hand')
LEG = ('thigh', 'shin')
MOUTH_REQUIRED = ('mouth_rest', 'mouth_closed', 'mouth_open')
SPEECH_SHAPES = {'mouth_closed': (0, 0), 'mouth_small': (2, 1), 'mouth_open': (5, 0),
                 'mouth_wide': (9, 0), 'mouth_spread': (3, 3), 'mouth_round': (3, -4)}
MOUTH_OPTIONAL = ('mouth_small', 'mouth_wide', 'mouth_spread', 'mouth_round', 'mouth_scared')
FROWN_OPTIONAL = tuple(name + '_frown' for name in SPEECH_SHAPES)
EYES_OPTIONAL = ('eyes_half', 'eyes_closed', 'eyes_scared')
CUTS = ('mouth_cut',)
MIN_BODY_HEIGHT = 240


def file_sha(path):
    """sha256 of a character file. JSON is text that git checks out with CRLF
    on Windows and LF elsewhere, so its line endings do not count. Images are
    hashed byte for byte."""
    data = Path(path).read_bytes()
    if Path(path).suffix.lower() == '.json':
        data = data.replace(b'\r\n', b'\n')
    return hashlib.sha256(data).hexdigest()
MAX_SIDE = 3000


class FormatError(ValueError):
    """The folder does not follow the standard; message says what to fix."""


def body_parts(view, body_type):
    s1, s2 = SIDES[view]
    names = ['head', 'torso']
    names += ['pelvis'] if body_type == 'legs' else ['skirt']
    for s in (s1, s2):
        names += [f'{p}_{s}' for p in ARM]
        if body_type == 'legs':
            names += [f'{p}_{s}' for p in LEG]
        names.append(f'foot_{s}')
    return tuple(names)


def face_parts(view):
    """(required, optional) face sprites; the back view has no face."""
    if view == 'back':
        return (), ()
    return MOUTH_REQUIRED, MOUTH_OPTIONAL + FROWN_OPTIONAL + EYES_OPTIONAL + CUTS


def read_manifest(folder):
    folder = Path(folder)
    path = folder / 'character.json'
    if not path.is_file():
        raise FormatError(f'{folder.name}: character.json is missing')
    try:
        m = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        raise FormatError(f'character.json is not valid JSON: {exc}') from exc
    problems = []
    if m.get('schema') != SCHEMA:
        problems.append(f'schema must be "{SCHEMA}"')
    if not isinstance(m.get('id'), str) or not ID.fullmatch(m['id']):
        problems.append('id must look like char_new_name')
    elif m['id'] != folder.name:
        problems.append(f'id {m["id"]} must equal the folder name {folder.name}')
    if m.get('gender') not in ('male', 'female'):
        problems.append('gender must be male or female')
    if m.get('body_type') not in BODY_TYPES:
        problems.append(f'body_type must be one of {BODY_TYPES}')
    views = m.get('views')
    if not isinstance(views, list) or 'side' not in views or 'front' not in views or set(views) - set(VIEWS) or len(set(views)) != len(views):
        problems.append('views must list "side" and "front", optionally "back"')
    for k in ('description',):
        if k in m and not isinstance(m[k], str):
            problems.append(f'{k} must be text')
    if 'voice_style' in m:
        from cartoon.voice.voice_styles import STYLES
        if m['voice_style'] not in STYLES:
            problems.append(f'unknown voice_style {m["voice_style"]!r}')
    accessories = m.get('accessories', [])
    if not isinstance(accessories, list):
        problems.append('accessories must be a list')
        accessories = []
    for a in accessories:
        if not isinstance(a, dict) or set(a) - {'name', 'view', 'parent', 'above'} or not {'name', 'view', 'parent', 'above'} <= set(a):
            problems.append('each accessory needs exactly name, view, parent and above')
            continue
        if not re.fullmatch(r'acc_[a-z][a-z0-9_]*', str(a['name'])):
            problems.append(f'accessory name {a["name"]!r} must look like acc_gamcha')
        if a['view'] not in (views or ()):
            problems.append(f'{a["name"]}: view {a["view"]!r} is not one of the character views')
        elif m.get('body_type') in BODY_TYPES:
            parts = body_parts(a['view'], m['body_type'])
            if a['parent'] not in parts:
                problems.append(f'{a["name"]}: parent must be a body part of the {a["view"]} view')
            if a['above'] not in parts + ('back', 'front'):
                problems.append(f'{a["name"]}: above must be a body part, "back" or "front"')
    if problems:
        raise FormatError('; '.join(problems))
    return m


def _open(path):
    try:
        with Image.open(path) as im:
            im.load()
            if im.mode != 'RGBA':
                raise FormatError(f'{path.parent.name}/{path.name}: must be an RGBA PNG with a transparent background')
            return im.copy()
    except FormatError:
        raise
    except Exception as exc:
        raise FormatError(f'{path.parent.name}/{path.name}: unreadable image ({type(exc).__name__})') from exc


def load_view(folder, view, manifest):
    """Validated {name: RGBA image} for one view, plus the canvas size."""
    folder = Path(folder) / view
    if not folder.is_dir():
        raise FormatError(f'{view}/ folder is missing')
    body = body_parts(view, manifest['body_type'])
    required, optional = face_parts(view)
    extra = tuple(a['name'] for a in manifest.get('accessories', []) if a['view'] == view)
    known = set(body) | set(required) | set(optional) | set(extra)
    files = {p.stem: p for p in folder.glob('*.png')}
    missing = [n for n in body + required + extra if n not in files]
    if missing:
        raise FormatError(f'{view}: missing parts {", ".join(missing)}')
    unknown = sorted(set(files) - known)
    if unknown:
        raise FormatError(f'{view}: unknown part files {", ".join(unknown)} (check spelling against the standard)')
    images = {n: _open(p) for n, p in files.items()}
    sizes = {im.size for im in images.values()}
    if len(sizes) != 1:
        raise FormatError(f'{view}: every part must use the same canvas size, found {sorted(sizes)}')
    size = sizes.pop()
    if not all(32 <= v <= MAX_SIDE for v in size):
        raise FormatError(f'{view}: canvas {size} outside 32..{MAX_SIDE} pixels')
    for n, im in images.items():
        if n == 'mouth_cut':
            continue
        a = np.asarray(im.getchannel('A'))
        if a.max() < 128:
            raise FormatError(f'{view}/{n}.png is empty')
        if a.min() != 0:
            raise FormatError(f'{view}/{n}.png has no transparent background')
    return images, size
