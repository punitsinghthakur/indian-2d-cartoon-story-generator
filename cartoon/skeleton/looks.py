"""V0.6.1a character looks: new characters from a standard base by changing clothes.

A look entry in assetRegistry.json names an approved standard base (renderer
skeleton_rig, field "base") and a look. The base keeps every movement,
posture, held prop, face and lip-sync shape. This module only recolours the
base's part images and draws simple extras on the head, so a new character of
this kind needs registry data, no new code and no new rigging.

The base's wardrobe.json, next to its character.json, names the base's
materials by colour range. It is written once per base:

  {"schema": "wardrobe/1", "base": "char_std_grandmother",
   "materials": {"saree": {"label": "साड़ी", "hue": [312, 356], "sat": [.42, .8],
                           "val": [.16, .54], "parts": ["torso", "skirt", "upper_arm_*"]},
                 "border": {..., "min_width": 3},       # bands at least 2*3+1 px wide
                 "jewelry": {..., "exclude": ["border"]}}}

look = {
  "colors": {"saree": [r, g, b], "border": [r, g, b], "hair": [r, g, b]},
  "print": {"on": "saree", "pattern": "dots", "color": [r, g, b], "size": 1.0},
  "extras": [{"kind": "glasses"}, {"kind": "topi", "color": [r, g, b]}]
}

A recoloured material keeps the base's shading: each pixel's brightness
relative to the material's median brightness scales the new colour.
"""
from fnmatch import fnmatch
from functools import lru_cache
from pathlib import Path
import json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SCHEMA = 'wardrobe/1'
WARDROBE = 'wardrobe.json'
LOOK_KEYS = {'colors', 'print', 'extras'}
RULE_KEYS = {'label', 'hue', 'sat', 'val', 'parts', 'rows', 'min_width', 'exclude', 'spare_eyes'}
PATTERNS = ('dots', 'buti', 'stripes', 'checks')
EXTRAS = {
    # kind: (default colour, needs a face)
    'glasses': ((38, 30, 30), True),
    'bindi': ((196, 24, 40), True),
    'tilak': ((222, 92, 26), True),
    'moustache': (None, True),           # None: the look's hair colour
    'beard': (None, True),
    'topi': ((246, 244, 236), False),
    'pagdi': ((226, 132, 34), False),
}
FACE_SPRITE = ('mouth_', 'eyes_')
MARGIN = {'hue': 4., 'sat': .05, 'val': .05}
SHADE = (.25, 1.6)


def _rgb(c, where):
    if not isinstance(c, list) or len(c) != 3 or not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 255 for v in c):
        raise ValueError(f'{where}: a colour is [r, g, b] with values 0..255')
    return tuple(float(v) for v in c)


def _range(r, lo, hi, where):
    if not isinstance(r, list) or len(r) != 2 or not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi for v in r):
        raise ValueError(f'{where}: needs [low, high] within {lo}..{hi}')
    return r


def validate_wardrobe(w, base):
    if not isinstance(w, dict) or w.get('schema') != SCHEMA or w.get('base') != base:
        raise ValueError(f'{base}/{WARDROBE}: needs schema "{SCHEMA}" and base "{base}"')
    mats = w.get('materials')
    if not isinstance(mats, dict) or not mats:
        raise ValueError(f'{base}/{WARDROBE}: materials must name at least one material')
    for name, rule in mats.items():
        where = f'{base}/{WARDROBE} {name}'
        if not isinstance(rule, dict) or set(rule) - RULE_KEYS or not {'hue', 'sat', 'val'} <= set(rule):
            raise ValueError(f'{where}: needs hue, sat and val; may have {sorted(RULE_KEYS - {"hue", "sat", "val"})}')
        _range(rule['hue'], 0, 360, f'{where} hue')
        if _range(rule['sat'], 0, 1, f'{where} sat')[0] > rule['sat'][1] or \
                _range(rule['val'], 0, 1, f'{where} val')[0] > rule['val'][1]:
            raise ValueError(f'{where}: sat and val ranges go from low to high')
        parts = rule.get('parts', ['*'])
        if not isinstance(parts, list) or not parts or not all(isinstance(p, str) and p for p in parts):
            raise ValueError(f'{where}: parts is a list of part names or patterns such as "upper_arm_*"')
        rows = rule.get('rows', [0, 10000])
        if not isinstance(rows, list) or len(rows) != 2 or not all(
                isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 10000 for v in rows) or rows[0] >= rows[1]:
            raise ValueError(f'{where}: rows is [first, last] canvas row, whole numbers from top to bottom')
        mw = rule.get('min_width', 0)
        if not isinstance(mw, int) or isinstance(mw, bool) or not 0 <= mw <= 12:
            raise ValueError(f'{where}: min_width is a whole number of pixels 0..12')
        ex = rule.get('exclude', [])
        if not isinstance(ex, list) or not all(e in mats and e != name for e in ex):
            raise ValueError(f'{where}: exclude names other materials of this wardrobe')
        if any('exclude' in mats[e] for e in ex):
            raise ValueError(f'{where}: an excluded material cannot itself exclude others')
        if not isinstance(rule.get('spare_eyes', False), bool):
            raise ValueError(f'{where}: spare_eyes is true or false')
    return w


@lru_cache(maxsize=16)
def read_wardrobe(folder):
    path = Path(folder) / WARDROBE
    if not path.is_file():
        raise ValueError(f'{Path(folder).name}: {WARDROBE} is missing, so it has no changeable clothes')
    try:
        w = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as exc:
        raise ValueError(f'{Path(folder).name}/{WARDROBE}: not valid JSON ({exc})') from exc
    return validate_wardrobe(w, Path(folder).name)


def validate_look(look, wardrobe):
    """Raise ValueError naming what to fix; return the look unchanged."""
    mats = wardrobe['materials']
    if not isinstance(look, dict) or not look or set(look) - LOOK_KEYS:
        raise ValueError(f'look has only {sorted(LOOK_KEYS)}')
    colors = look.get('colors', {})
    if not isinstance(colors, dict):
        raise ValueError('look colors maps a material to [r, g, b]')
    for name, c in colors.items():
        if name not in mats:
            raise ValueError(f'look colors: unknown material {name!r}; this base has {sorted(mats)}')
        _rgb(c, f'look colors {name}')
    pr = look.get('print')
    if pr is not None:
        if not isinstance(pr, dict) or set(pr) - {'on', 'pattern', 'color', 'size'} or not {'on', 'pattern', 'color'} <= set(pr):
            raise ValueError('look print needs on, pattern and color; size is optional')
        if pr['on'] not in mats:
            raise ValueError(f'look print: unknown material {pr["on"]!r}; this base has {sorted(mats)}')
        if pr['pattern'] not in PATTERNS:
            raise ValueError(f'look print: pattern is one of {list(PATTERNS)}')
        _rgb(pr['color'], 'look print color')
        size = pr.get('size', 1.)
        if not isinstance(size, (int, float)) or isinstance(size, bool) or not .4 <= size <= 2.5:
            raise ValueError('look print: size is 0.4..2.5')
    extras = look.get('extras', [])
    if not isinstance(extras, list):
        raise ValueError('look extras is a list such as [{"kind": "glasses"}]')
    kinds = []
    for e in extras:
        if not isinstance(e, dict) or set(e) - {'kind', 'color'} or e.get('kind') not in EXTRAS:
            raise ValueError(f'look extras: each has a kind from {sorted(EXTRAS)} and an optional color')
        if 'color' in e:
            _rgb(e['color'], f'look extras {e["kind"]}')
        kinds.append(e['kind'])
    if len(set(kinds)) != len(kinds):
        raise ValueError('look extras: each kind at most once')
    if {'topi', 'pagdi'} <= set(kinds):
        raise ValueError('look extras: a topi and a pagdi cannot be worn together')
    return look


# Colour measurement ---------------------------------------------------------
def hsv(rgb):
    """rgb float array (..., 3) in 0..1 -> hue degrees, saturation, value."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    v = rgb.max(-1)
    d = v - rgb.min(-1)
    s = np.where(v > 0, d / np.maximum(v, 1e-6), 0.)
    dd = np.maximum(d, 1e-6)
    h = np.where(v == r, ((g - b) / dd) % 6, np.where(v == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60
    return np.where(d < 1e-4, 0., h), s, v


def _band(x, lo, hi, m):
    return np.clip(np.minimum((x - lo) / m + .5, (hi - x) / m + .5), 0, 1)


def _hue_band(h, lo, hi, m):
    if lo <= hi:
        return np.maximum(_band(h, lo, hi, m), _band(h - 360, lo, hi, m) if hi + m > 360 else 0.)
    # A range across 0 degrees, such as [350, 10].
    return np.maximum(_band(h, lo, 360 + m, m), _band(h, -m, hi, m))


def matches(part, patterns):
    return any(fnmatch(part, p) for p in patterns) and not part == 'mouth_cut'


def _opened(weight, r):
    """Keep only bands at least 2r+1 pixels wide (a sari border, not a chain)."""
    if r <= 0:
        return weight
    m = Image.fromarray(np.uint8(weight > .5) * 255, 'L')
    m = m.filter(ImageFilter.MinFilter(2 * r + 1)).filter(ImageFilter.MaxFilter(2 * r + 1))
    m = m.filter(ImageFilter.MaxFilter(3))   # give back the soft edge pixels
    return weight * (np.asarray(m, np.float32) / 255)


def raw_weight(rgba, rule):
    """Membership 0..1 of every pixel in one material (before exclusions)."""
    a = np.asarray(rgba, np.float32) / 255
    h, s, v = hsv(a[..., :3])
    w = (_hue_band(h, *rule['hue'], MARGIN['hue']) * _band(s, *rule['sat'], MARGIN['sat'])
         * _band(v, *rule['val'], MARGIN['val']))
    w = np.where(a[..., 3] > 0, w, 0.).astype(np.float32)
    if 'rows' in rule:
        # A material that shares its colour with another one lower or higher
        # on the body (a gamcha and the dhoti seen through the kurta slits).
        y0, y1 = rule['rows']
        w[:y0] = 0
        w[y1 + 1:] = 0
    return _opened(w, rule.get('min_width', 0))


def eye_mask(parts):
    """Where the eyes are (dilated eye sprites): irises keep their colour."""
    sprite = next((parts[n] for n in ('eyes_half', 'eyes_closed') if n in parts), None)
    if sprite is None:
        return None
    m = np.zeros(sprite.size[::-1], np.float32)
    a = np.asarray(sprite.getchannel('A')) >= 128
    for x0, x1 in _runs(a.any(0)):
        if x1 - x0 < 3:
            continue
        ys = np.nonzero(a[:, x0:x1 + 1].any(1))[0]
        w = x1 - x0 + 1
        cy = (ys.min() + ys.max()) / 2
        r = .62 * w
        y, x = np.ogrid[:m.shape[0], :m.shape[1]]
        m = np.maximum(m, (((x - (x0 + x1) / 2) / r) ** 2 + ((y - cy) / r) ** 2 <= 1).astype(np.float32))
    return m


def weights(rgba, part, wardrobe, names, eyes=None):
    """{material: weight} for the named materials that apply to this part."""
    mats = wardrobe['materials']
    raw, out = {}, {}

    def get(n):
        if n not in raw:
            rule = mats[n]
            raw[n] = raw_weight(rgba, rule) if matches(part, rule.get('parts', ['*'])) else None
            if raw[n] is not None and rule.get('spare_eyes') and eyes is not None:
                raw[n] = raw[n] * (1 - eyes)
        return raw[n]
    for n in names:
        w = get(n)
        if w is None:
            continue
        for e in mats[n].get('exclude', []):
            x = get(e)
            if x is not None:
                w = w * (1 - x)
        out[n] = w
    return out


# Patterns ---------------------------------------------------------------------
@lru_cache(maxsize=16)
def pattern_alpha(size, kind, step):
    """Pattern coverage 0..1 on the view canvas, drawn at 3x and reduced."""
    S = 3
    W, H = size
    im = Image.new('L', (W * S, H * S))
    d = ImageDraw.Draw(im)
    st = step * S
    if kind == 'dots':
        r = st * .16
        for j, y in enumerate(np.arange(0, H * S + st, st)):
            for x in np.arange((j % 2) * st / 2, W * S + st, st):
                d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    elif kind == 'buti':
        r = st * .11
        for j, y in enumerate(np.arange(0, H * S + st, st)):
            for x in np.arange((j % 2) * st / 2, W * S + st, st):
                for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)):
                    d.ellipse((x + dx - r, y + dy - r, x + dx + r, y + dy + r), fill=255)
                d.ellipse((x - r * .55, y - r * .55, x + r * .55, y + r * .55), fill=0)
    elif kind == 'stripes':
        for y in np.arange(0, H * S + st, st):
            d.rectangle((0, y, W * S, y + st * .34), fill=255)
    elif kind == 'checks':
        lw = max(S, st * .14)
        for y in np.arange(0, H * S + st, st):
            d.rectangle((0, y, W * S, y + lw), fill=200)
        for x in np.arange(0, W * S + st, st):
            d.rectangle((x, 0, x + lw, H * S), fill=200)
    return np.asarray(im.resize(size, Image.Resampling.LANCZOS), np.float32) / 255


# Recolouring --------------------------------------------------------------------
def references(parts, wardrobe, names):
    """Median brightness of each material over all parts of one view."""
    vals = {n: [] for n in names}
    eyes = eye_mask(parts)
    for part, im in parts.items():
        a = np.asarray(im, np.float32) / 255
        _, _, v = hsv(a[..., :3])
        for n, w in weights(im, part, wardrobe, names, eyes).items():
            sel = w > .5
            if sel.any():
                vals[n].append(v[sel])
    return {n: (float(np.median(np.concatenate(x))) if x else 1.) for n, x in vals.items()}


def recolor_parts(parts, look, wardrobe, body_height):
    """New {part: RGBA} for one view; alpha and untouched pixels unchanged."""
    colors = {n: np.array(_rgb(c, n)) / 255 for n, c in look.get('colors', {}).items()}
    pr = look.get('print')
    names = sorted(set(colors) | ({pr['on']} if pr else set()))
    if not names:
        return dict(parts)
    ref = references(parts, wardrobe, names)
    size = next(iter(parts.values())).size
    pat = None
    if pr:
        step = max(6, round(.036 * body_height * pr.get('size', 1.)))
        pat = pattern_alpha(size, pr['pattern'], step)
    out = {}
    eyes = eye_mask(parts)
    for part, im in parts.items():
        ws = weights(im, part, wardrobe, names, eyes)
        if not ws:
            out[part] = im
            continue
        a = np.asarray(im, np.float32) / 255
        rgb = a[..., :3]
        _, _, v = hsv(rgb)
        acc = np.zeros_like(rgb)
        total = np.zeros(v.shape, np.float32)
        for n, w in ws.items():
            if n not in colors:
                continue
            shade = np.clip(v / max(ref[n], 1e-3), *SHADE)[..., None]
            acc += w[..., None] * np.clip(colors[n] * shade, 0, 1)
            total += w
        k = np.minimum(1, total)[..., None]
        new = rgb * (1 - k) + acc / np.maximum(total, 1e-6)[..., None] * k
        if pat is not None and pr['on'] in ws:
            w = ws[pr['on']]
            shade = np.clip(v / max(ref[pr['on']], 1e-3), *SHADE)[..., None]
            p = (pat * w)[..., None]
            new = new * (1 - p) + np.clip(np.array(pr['color']) / 255 * shade, 0, 1) * p
        res = np.concatenate([np.clip(new, 0, 1), a[..., 3:]], -1)
        out[part] = Image.fromarray(np.uint8(np.round(res * 255)), 'RGBA')
    return out


# Head landmarks and extras ------------------------------------------------------
def _runs(mask_cols):
    runs, start = [], None
    for x, on in enumerate(mask_cols):
        if on and start is None:
            start = x
        if not on and start is not None:
            runs.append((start, x - 1))
            start = None
    if start is not None:
        runs.append((start, len(mask_cols) - 1))
    return runs


def landmarks(parts, face, view):
    """Head box, eye centres and the mouth box, all in canvas pixels."""
    head = np.asarray(parts['head'].getchannel('A')) >= 128
    ys, xs = np.nonzero(head)
    box = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
    eyes = []
    sprite = next((parts[n] for n in ('eyes_closed', 'eyes_half') if n in parts), None)
    if face and sprite is not None:
        m = np.asarray(sprite.getchannel('A')) >= 128
        for x0, x1 in _runs(m.any(0)):
            if x1 - x0 < 3:
                continue
            ey = np.nonzero(m[:, x0:x1 + 1].any(1))[0]
            eyes.append(((x0 + x1) / 2, (ey.min() + ey.max()) / 2, x1 - x0 + 1))
        if view == 'side' and len(eyes) > 1:
            eyes = [max(eyes, key=lambda e: e[0])]        # the camera-near eye faces right
    mouth = tuple(face['mouth_region']) if face and face.get('mouth_region') else None
    return {'box': box, 'eyes': eyes, 'mouth': mouth, 'mask': head}


def _top(mask, x):
    col = np.nonzero(mask[:, int(round(x))])[0]
    return int(col.min()) if len(col) else None


def _front(mask, y):
    row = np.nonzero(mask[int(round(y))])[0]
    return int(row.max()) if len(row) else None


def _row_span(mask, y):
    row = np.nonzero(mask[int(round(y))])[0]
    return (int(row.min()), int(row.max())) if len(row) else None


def _darker(c, k=.62):
    return tuple(int(v * k) for v in c)


def extras_layer(size, view, look, marks, hair_rgb):
    """The extras of a look on a transparent head-canvas layer, or None."""
    extras = look.get('extras', [])
    if not extras or view == 'back':
        return None
    S = 3
    im = Image.new('RGBA', (size[0] * S, size[1] * S))
    d = ImageDraw.Draw(im)
    P = lambda pts: [(x * S, y * S) for x, y in pts]
    x0, y0, x1, y1 = marks['box']
    hh = y1 - y0
    lw = max(2, round(hh * .014)) * S
    eyes = marks['eyes']
    mask = marks['mask']
    eye_y = min(e[1] for e in eyes) if eyes else y0 + .55 * hh
    order = {'topi': 0, 'pagdi': 0, 'bindi': 1, 'tilak': 1, 'beard': 2, 'moustache': 2, 'glasses': 3}
    for e in sorted(extras, key=lambda e: order[e['kind']]):
        kind = e['kind']
        default, needs_face = EXTRAS[kind]
        col = tuple(int(v) for v in e.get('color') or default or hair_rgb)
        if needs_face and not eyes:
            continue
        if kind == 'glasses':
            r = max(4., .62 * max(w for _, _, w in eyes))
            for cx, cy, _ in eyes:
                d.ellipse(P([(cx - r, cy - r), (cx + r, cy + r)]), fill=(235, 245, 255, 38), outline=col + (255,), width=lw)
            if view == 'front' and len(eyes) >= 2:
                (ax, ay, _), (bx, by, _) = sorted(eyes)[:1] + sorted(eyes)[-1:]
                d.line(P([(ax + r, ay - r * .15), (bx - r, by - r * .15)]), fill=col + (255,), width=lw)
                for cx, cy, sgn in ((ax - r, ay, -1), (bx + r, by, 1)):
                    span = _row_span(mask, cy)
                    if span:
                        edge = span[0] if sgn < 0 else span[1]
                        d.line(P([(cx, cy - r * .2), (edge - sgn * 1.5, cy - r * .3)]), fill=col + (255,), width=lw)
            else:
                cx, cy, _ = eyes[0]
                ear = ((x0 + x1) / 2, (y0 + y1) / 2)
                d.line(P([(cx - r, cy - r * .2), (ear[0] + .04 * hh, cy - r * .35)]), fill=col + (255,), width=lw)
        elif kind in ('bindi', 'tilak'):
            if view == 'front':
                cx = sum(ex for ex, _, _ in eyes) / len(eyes)
            else:
                fx = _front(mask, eye_y - .13 * hh)
                cx = (fx if fx is not None else eyes[0][0]) - .03 * hh
            cy = eye_y - .13 * hh
            if kind == 'bindi':
                r = max(2., .019 * hh)
                d.ellipse(P([(cx - r, cy - r), (cx + r, cy + r)]), fill=col + (255,))
            else:
                w2, h2 = max(1.5, .011 * hh), .055 * hh
                d.rounded_rectangle(P([(cx - w2, cy - h2), (cx + w2, cy + h2 * .5)]), radius=w2 * S, fill=col + (255,))
        elif kind == 'moustache':
            if not marks['mouth']:
                continue
            mx0, my0, mx1, my1 = marks['mouth']
            mw, mh = mx1 - mx0, my1 - my0
            top = my0 + .02 * mh
            if view == 'front':
                cx = (mx0 + mx1) / 2
                for sgn in (-1, 1):
                    pts = [(cx, top), (cx + sgn * mw * .34, top - mh * .02), (cx + sgn * mw * .46, top + mh * .16),
                           (cx + sgn * mw * .30, top + mh * .17), (cx + sgn * mw * .08, top + mh * .12), (cx, top + mh * .1)]
                    d.polygon(P(pts), fill=col + (255,), outline=_darker(col) + (255,))
            else:
                fx = mx1 - mw * .08
                pts = [(fx, top + mh * .02), (fx - mw * .46, top - mh * .02), (fx - mw * .62, top + mh * .18),
                       (fx - mw * .40, top + mh * .19), (fx - mw * .05, top + mh * .14)]
                d.polygon(P(pts), fill=col + (255,), outline=_darker(col) + (255,))
        elif kind == 'beard':
            if marks['mouth']:
                im.alpha_composite(_beard(view, col, marks, eye_y, lw))
        elif kind in ('topi', 'pagdi'):
            layer = _headwear(kind, view, col, marks, eye_y, lw)
            if layer is not None:
                im.alpha_composite(layer)
    return im.resize(size, Image.Resampling.LANCZOS)


def _chin(view, mask, my0, y1):
    """Row of the bottom of the chin: in front, where the face has narrowed to
    the neck; from the side, where the front edge of the face steps back."""
    rows = [y for y in range(int(my0), y1 + 1) if mask[y].any()]
    if len(rows) < 8:
        return float(y1)
    if view == 'front':
        width = {y: int(np.ptp(np.nonzero(mask[y])[0])) + 1 for y in rows}
        tail = rows[-max(4, len(rows) // 5):]
        neck = float(np.median([width[y] for y in tail]))
        for y in rows:
            if width[y] <= neck * 1.15 + 2:
                return float(y)
        return float(y1)
    front = {y: int(np.nonzero(mask[y])[0].max()) for y in rows}
    start = int(my0 + .25 * (y1 - my0))
    steps = [(front[y + 3] - front[y], y) for y in rows if y >= start and y + 3 in front]
    return float(min(steps)[1] + 1) if steps else float(y1)


def _beard(view, col, marks, eye_y, lw):
    """A full beard at 3x size: from the sideburns down the cheeks and round
    the jaw, tapering below the chin, open over the lips so the speaking
    mouth stays visible, with an outline and a few hair strokes."""
    S = 3
    mask = marks['mask']
    x0, y0, x1, y1 = marks['box']
    hh = y1 - y0
    mx0, my0, mx1, my1 = marks['mouth']
    chin = _chin(view, mask, my0, y1)
    lip = my0 + .5 * (chin - my0)
    gap = chin - my0
    span = lambda y: _row_span(mask, min(max(y, y0), y1)) or (x0, x1)
    if view == 'front':
        cx = (mx0 + mx1) / 2
        if marks['eyes']:
            cx = sum(e[0] for e in marks['eyes']) / len(marks['eyes'])
        ysb = eye_y + .10 * hh
        (la, ra), (ll, rl) = span(ysb), span(lip)
        wl = rl - ll
        jaw = span(chin - .05 * hh)
        wc = jaw[1] - jaw[0]
        # Keep off the ears: start inside the head outline at the sideburn and
        # reach the outline of the jaw by the lips.
        inset = lambda y: .10 * hh * float(np.clip((lip - y) / max(lip - ysb, 1e-6), 0, 1)) ** .5
        la, ra = la + inset(ysb), ra - inset(ysb)
        left = [(la, ysb), (la + .09 * (ra - la), ysb), (cx - .40 * wl, lip - .05 * hh),
                (cx - .22 * wl, lip - .06 * hh)]
        right = [(2 * cx - x, y) for x, y in left]
        top = left + [(cx, lip - .065 * hh)] + right[::-1]
        side_y = np.linspace(ysb, chin - 1, 7)
        down = [(ra, ysb)] + [(span(y)[1] + 3 - inset(y), y) for y in side_y[1:]] + \
               [(cx + .36 * wc, chin), (cx + .16 * wc, chin + .08 * hh), (cx, chin + .11 * hh),
                (cx - .16 * wc, chin + .08 * hh), (cx - .36 * wc, chin)] + \
               [(span(y)[0] - 3 + inset(y), y) for y in side_y[::-1][:-1]]
        pts = top + down
        hw, hh2 = .27 * wl, .16 * gap
        hole = (cx - hw, lip - hh2, cx + hw, lip + hh2)
        tip = (cx, chin + .11 * hh)
    else:
        ear = (x0 + x1) / 2 + .03 * hh
        ysb = eye_y + .06 * hh
        fl = span(lip)[1]
        fc = span(chin - 1)[1]
        depth = fl - ear
        pts = [(ear, ysb), (ear + .07 * hh, ysb), (fl - .32 * depth, lip - .05 * hh),
               (fl - .10 * depth, lip - .065 * hh), (fl + 4, lip - .065 * hh)] + \
              [(span(y)[1] + 3, y) for y in np.linspace(lip, chin - 1, 4)[1:]] + \
              [(fc - .02 * hh, chin + .05 * hh), (fc - .09 * hh, chin + .10 * hh), (fc - .20 * hh, chin + .04 * hh),
               (ear + .08 * hh, chin - .03 * hh), (ear - .01 * hh, chin - .10 * hh)]
        hole = (fl - .30 * depth, lip - .16 * gap, fl + 3, lip + .16 * gap)
        tip = (fc - .09 * hh, chin + .10 * hh)
    layer = Image.new('L', (mask.shape[1] * S, mask.shape[0] * S))
    ImageDraw.Draw(layer).polygon([(x * S, y * S) for x, y in pts], fill=255)
    ImageDraw.Draw(layer).ellipse([hole[0] * S, hole[1] * S, hole[2] * S, hole[3] * S], fill=0)
    a = np.asarray(layer, np.uint8).copy()
    # On the face only above the chin; below it the beard hangs free.
    face = np.asarray(Image.fromarray(np.uint8(mask) * 255, 'L').resize(layer.size, Image.Resampling.NEAREST)).copy()
    face[int(chin * S):] = 255
    a = np.minimum(a, face)
    inner = np.asarray(Image.fromarray(a, 'L').filter(ImageFilter.MinFilter(2 * (lw // 2) + 1)))
    out = np.zeros(a.shape + (4,), np.uint8)
    out[..., :3] = _darker(col)
    out[inner > 0, :3] = col
    out[..., 3] = a
    im = Image.fromarray(out, 'RGBA')
    # Hair strokes, pointing down to the beard's tip.
    d = ImageDraw.Draw(im)
    step = max(3., .045 * hh)
    stroke = _darker(col, .8) + (255,)
    for y in np.arange(lip - .02 * hh, chin + .08 * hh, step):
        for x in np.arange(x0 + (y // step % 2) * step / 2, x1, step):
            if not (0 <= int(y * S) < inner.shape[0] and 0 <= int(x * S) < inner.shape[1]) or not inner[int(y * S), int(x * S)]:
                continue
            dx, dy = tip[0] - x, tip[1] - y
            n = max(1e-6, (dx * dx + dy * dy) ** .5)
            L = .03 * hh
            qx, qy = x + dx / n * L, y + dy / n * L
            if 0 <= int(qy * S) < inner.shape[0] and 0 <= int(qx * S) < inner.shape[1] and inner[int(qy * S), int(qx * S)]:
                d.line([(x * S, y * S), (qx * S, qy * S)], fill=stroke, width=max(1, lw // 2))
    return im


def _headwear(kind, view, col, marks, eye_y, lw):
    """A Gandhi topi (boat-shaped cap) or a wrapped pagdi on the hair, drawn at 3x size."""
    S = 3
    mask = marks['mask']
    x0, y0, x1, y1 = marks['box']
    hh = y1 - y0
    big = kind == 'pagdi'
    yb = min(y0 + (.36 if big else .25) * hh, eye_y - (.16 if big else .2) * hh)
    span = _row_span(mask, yb)
    if not span:
        return None
    cx, w = (span[0] + span[1]) / 2, span[1] - span[0]
    tops = [t for t in (_top(mask, x) for x in np.linspace(span[0] + 2, span[1] - 2, 15)) if t is not None]
    top = min(tops) if tops else y0
    H, W = mask.shape
    layer = Image.new('RGBA', (W * S, H * S))
    out = _darker(col, .55) + (255,)
    P = lambda pts: [(x * S, y * S) for x, y in pts]
    if not big:
        w *= .92
        yt = top - .015 * hh
        yb = max(yb, yt + .17 * hh)
        if view == 'side':
            # Long boat shape: pointed ends, the front a little lower.
            back, front = cx - w * .52, cx + w * .5
            pts = [(back, yb - .05 * hh), (back + w * .1, yt + .03 * hh), (front - w * .08, yt + .05 * hh),
                   (front, yb + .01 * hh), (cx, yb + .03 * hh)]
        else:
            pts = [(cx - w / 2, yb + .02 * hh), (cx - w / 2 + w * .1, yt + .02 * hh), (cx, yt + .05 * hh),
                   (cx + w / 2 - w * .1, yt + .02 * hh), (cx + w / 2, yb + .02 * hh), (cx, yb + .035 * hh)]
        ImageDraw.Draw(layer).polygon(P(pts), fill=col + (255,))
        d = ImageDraw.Draw(layer)
        d.line(P(pts + [pts[0]]), fill=out, width=lw)
        fold = [(pts[1][0] + w * .04, pts[1][1] + .035 * hh), (pts[-3][0] - w * .04, pts[-3][1] + .035 * hh)] if view != 'side' \
            else [(pts[1][0] + w * .04, pts[1][1] + .03 * hh), (pts[2][0] - w * .04, pts[2][1] + .03 * hh)]
        d.line(P(fold), fill=_darker(col, .8) + (255,), width=max(S, lw // 2))
        return layer
    # Pagdi: a dome a little wider than the head with wrapped bands.
    w *= 1.1
    yt = top - .09 * hh
    dome = Image.new('L', layer.size)
    pts = [(cx - w / 2, yb)]
    for k in range(1, 24):
        a = math.pi * k / 24
        pts.append((cx - math.cos(a) * w / 2, yb - math.sin(a) ** .8 * (yb - yt)))
    pts.append((cx + w / 2, yb))
    pts.append((cx, yb + .03 * hh))
    if view == 'side':
        pts = [(cx - w * .62, yb - .12 * hh)] + pts      # wrapped bulk at the back
    ImageDraw.Draw(dome).polygon(P(pts), fill=255)
    base = Image.new('RGBA', layer.size, col + (255,))
    bands = Image.new('RGBA', layer.size)
    d = ImageDraw.Draw(bands)
    band_h = (yb - yt) / 4.2
    light, dark = tuple(min(255, int(v * 1.12 + 10)) for v in col), _darker(col, .8)
    for k in range(-2, 7):
        y = yt + k * band_h
        tilt = .45 * band_h
        poly = [(cx - w, y + tilt * 2), (cx, y), (cx + w, y + tilt * 2), (cx + w, y + tilt * 2 + band_h * .5),
                (cx, y + band_h * .5), (cx - w, y + tilt * 2 + band_h * .5)]
        d.polygon(P(poly), fill=(light if k % 2 else dark) + (150,))
        d.line(P([(cx - w, y + tilt * 2), (cx, y), (cx + w, y + tilt * 2)]), fill=_darker(col, .6) + (200,), width=max(S, lw // 2))
    base.alpha_composite(bands)
    base.putalpha(dome)
    layer.alpha_composite(base)
    ImageDraw.Draw(layer).line(P(pts + [pts[0]]), fill=out, width=lw)
    return layer


def hair_color(look, parts, wardrobe):
    """The look's hair colour, else the base's median hair colour."""
    if 'hair' in look.get('colors', {}):
        return tuple(int(v) for v in look['colors']['hair'])
    if 'hair' in wardrobe['materials'] and 'head' in parts:
        a = np.asarray(parts['head'], np.float32)
        w = weights(parts['head'], 'head', wardrobe, ['hair'], eye_mask(parts)).get('hair')
        if w is not None and (w > .5).any():
            return tuple(int(v) for v in np.median(a[..., :3][w > .5], 0))
    return (40, 30, 26)
