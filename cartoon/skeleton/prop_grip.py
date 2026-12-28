"""V0.5.2 hand props: grip data and placement in a standardized character's hand.

Grip data lives in assets/props/grips.json, never in code. One record per
holdable prop, pinned to its art by sha256:

  grip         wrap (fingers round it: glass, phone, ladle), support (palm
               under it: thali, basket) or handle (hangs from the fist:
               bucket, lantern, bag)
  point        grip point on the art, as a share of the image width/height
  held_height  drawn height as a share of the character's body height
  upright      true: stays vertical (gravity); false: turns with the hand
  axis         for a turning prop, the art direction (radians, y down) that
               lines up with the hand (wrist to fingertips)
  uses         what the prop is for: drink, phone, stir, eat_from, serve, carry
  status       draft (after estimate) or approved (after a human review)

tools/grip_prop.py estimates a record from the art, draws a review sheet and
approves it. A changed picture loses its approval until it is reviewed again.
"""
from cartoon.paths import PROJECT_ROOT
from functools import lru_cache
from pathlib import Path
import hashlib, json, math
import numpy as np
from PIL import Image

ROOT = PROJECT_ROOT
GRIPS = ROOT / 'assets' / 'props' / 'grips.json'
FORMAT = 'prop_grip/1'
GRIP_TYPES = ('wrap', 'support', 'handle')
USES = ('drink', 'phone', 'stir', 'eat_from', 'serve', 'carry')
HANDS = ('lead', 'other', 'both')
# Prop actions: the action needs a prop with this use in the lead hand.
ACTION_USE = {'drink': 'drink', 'phone': 'phone'}
# Point of the prop (share of its cut-out width, height) that the action puts
# on the body: the glass rim at the lips, the phone's speaker at the ear.
USE_CONTACT = {'drink': (.25, 0.), 'phone': (.5, .10)}
# Hands each movement moves itself; a prop there must suit the movement.
MOVED = {'namaste': ('lead', 'other'), 'point': ('lead',), 'give': ('lead',), 'pick': ('lead',),
         'eat': ('lead',), 'cook': ('lead', 'other'), 'serve': ('lead', 'other'),
         'drink': ('lead',), 'phone': ('lead',)}
# Uses a moved hand may hold (give offers whatever is held).
MOVED_OK = {'cook': {'lead': ('stir',)}, 'serve': {'both': ('serve',)}, 'give': {'lead': 'any'},
            'drink': {'lead': ('drink',)}, 'phone': {'lead': ('phone',)}}


def read(path=GRIPS):
    path = Path(path)
    if not path.is_file():
        return {'format': FORMAT, 'props': {}}
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('format') != FORMAT:
        raise ValueError(f'{path}: unknown grip format {data.get("format")!r}')
    return data


def art_path(prop_id):
    from cartoon.catalog.asset_registry import registry
    reg = registry()
    entry = reg.entry(prop_id)
    if entry is None or entry.get('type') != 'prop':
        raise ValueError(f'{prop_id}: not a registered prop')
    return reg.safe_path(entry['file'])


def sha(prop_id):
    return hashlib.sha256(art_path(prop_id).read_bytes()).hexdigest()


@lru_cache(maxsize=1)
def records():
    return read()['props']


REVIEWING = set()   # drafts tools/grip_prop.py may draw while a human reviews them


def approved(prop_id):
    """The approved grip record of a prop, or None (none, draft or art changed)."""
    r = records().get(prop_id)
    if not r or (r.get('status') != 'approved' and prop_id not in REVIEWING):
        return None
    try:
        if sha(prop_id) != r['sha256']:
            return None
    except (ValueError, OSError):
        return None
    return r


def problems():
    """Approved records whose art changed since the review."""
    out = []
    for pid, r in records().items():
        if r.get('status') == 'approved' and approved(pid) is None:
            out.append(f'{pid}: the picture changed after its grip was approved; run tools/grip_prop.py again')
    return out


def check_record(r):
    if r.get('grip') not in GRIP_TYPES:
        raise ValueError(f'grip must be one of {GRIP_TYPES}')
    u, v = r['point']
    if not (0 <= u <= 1 and 0 <= v <= 1):
        raise ValueError('grip point must lie on the picture')
    if not .02 <= r['held_height'] <= .6:
        raise ValueError('held_height must be .02 to .6 of the body height')
    if any(x not in USES for x in r.get('uses', [])):
        raise ValueError(f'uses must come from {USES}')


@lru_cache(maxsize=32)
def cutout(prop_id):
    """Art cropped to its opaque area, and the grip point in cropped pixels."""
    r = records()[prop_id]
    with Image.open(art_path(prop_id)) as im:
        im = im.convert('RGBA')
    box = im.getchannel('A').getbbox()
    g = (r['point'][0] * im.width - box[0], r['point'][1] * im.height - box[1])
    return im.crop(box), g


@lru_cache(maxsize=96)
def scaled(prop_id, body_height):
    """Prop at a character's source scale, and the grip point on it."""
    im, g = cutout(prop_id)
    k = records()[prop_id]['held_height'] * body_height / im.height
    out = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.Resampling.LANCZOS)
    return out, (g[0] * k, g[1] * k)


def rotation(r, hand_angle, tilt=0.):
    """Drawn angle of a held prop: upright props keep vertical (plus a drinking
    tilt); the others follow the hand."""
    return tilt if r['upright'] else hand_angle - r['axis']


def estimate(prop_id, grip, uses=(), at=None, held_height=None, upright=None, axis=None):
    """Draft grip record from the art's opaque area (reviewed before use)."""
    if grip not in GRIP_TYPES:
        raise ValueError(f'grip must be one of {GRIP_TYPES}')
    with Image.open(art_path(prop_id)) as im:
        im = im.convert('RGBA')
    a = np.asarray(im.getchannel('A')) >= 128
    ys, xs = np.nonzero(a)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    h = y1 - y0 + 1

    def centre(y):
        row = np.nonzero(a[int(y)])[0]
        return (row.min() + row.max()) / 2 if len(row) else (x0 + x1) / 2

    if grip == 'support':
        y = y1 - .06 * h                       # palm just under the bottom
        x = (x0 + x1) / 2
    elif grip == 'handle':
        top = np.nonzero(a[y0:y0 + max(2, round(.02 * h))].any(0))[0]
        x, y = (top.min() + top.max()) / 2, y0 + .03 * h
    else:
        frac = at if at is not None else (.62 if 'phone' in uses else .2 if 'stir' in uses else .55)
        y = y0 + frac * h
        x = centre(y)
    default_h = {'drink': .12, 'phone': .11, 'stir': .26, 'eat_from': .16, 'serve': .16, 'carry': .22}
    r = {'sha256': sha(prop_id), 'size': list(im.size), 'grip': grip,
         'point': [round(float(x) / im.width, 4), round(float(y) / im.height, 4)],
         'held_height': held_height or next((default_h[u] for u in uses if u in default_h), .15),
         'upright': (grip != 'wrap' or not ({'phone', 'stir'} & set(uses))) if upright is None else upright,
         'axis': axis if axis is not None else (-math.pi / 2 if 'phone' in uses else math.pi / 2),
         'uses': list(uses), 'status': 'draft', 'profile': FORMAT}
    check_record(r)
    return r


def write(data, path=GRIPS):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    records.cache_clear()
    cutout.cache_clear()
    scaled.cache_clear()


def hand_sides(view, lead):
    other = {'near': 'far', 'far': 'near', 'left': 'right', 'right': 'left'}[lead]
    return {'lead': lead, 'other': other}


def held_issues(held, actions, posture_kinds=('stand',)):
    """Story checks for one standardized character's held_props:
    [(location suffix, message)]."""
    out = []
    used = {}
    for k, item in enumerate(held):
        where = f'.held_props[{k}]'
        if not isinstance(item, dict):
            out.append((where, 'each held prop must be an object'))
            continue
        pid, hand = item.get('asset'), item.get('hand')
        r = approved(pid) if isinstance(pid, str) else None
        if r is None:
            out.append((where, f'{pid} has no approved grip; run tools/grip_prop.py estimate and approve'))
            continue
        if hand not in HANDS:
            out.append((where, f'hand must be one of {HANDS}'))
            continue
        if hand == 'both' and r['grip'] != 'support':
            out.append((where, 'only a prop held from below (support grip) can take both hands'))
        if hand in used or (hand == 'both' and used) or 'both' in used:
            out.append((where, 'one prop per hand'))
        used[hand] = r
    if out:
        return out
    if 'sleep' in posture_kinds and used:
        out.append(('', 'put the props down before sleeping (V0.5.2b); a sleeping character holds nothing'))
    for act in actions:
        need = ACTION_USE.get(act)
        if need and need not in used.get('lead', {}).get('uses', []):
            out.append(('', f'{act} needs a prop with use "{need}" in the lead hand'))
        for hand in MOVED.get(act, ()):
            for h in ((hand, 'both') if hand in ('lead', 'other') else (hand,)):
                if h in used:
                    ok = MOVED_OK.get(act, {}).get(h, ())
                    if ok != 'any' and not set(used[h].get('uses', [])) & set(ok):
                        out.append(('', f'{act} needs the {hand} hand free; it holds a prop'))
    return list(dict.fromkeys(out))


WINDOW = ('from', 'until')


def timed(held):
    """True when a held prop is held only part of the scene (V0.5.9)."""
    return any(isinstance(i, dict) and any(k in i for k in WINDOW) for i in held)


def cue_position(cue, lines):
    """A line cue as a sortable (line, edge) pair, or None if it is not one."""
    if not isinstance(cue, dict) or set(cue) - {'line', 'edge'}:
        return None
    line, edge = cue.get('line'), cue.get('edge', 'start')
    if isinstance(line, bool) or not isinstance(line, int) or not 1 <= line <= lines or edge not in ('start', 'end'):
        return None
    return (line, 0 if edge == 'start' else 1)


def timed_held_issues(held, actor, lines, check_actions=True):
    """V0.5.9: held_issues for props held from one speech line until another
    ("from"/"until": {"line": n} or {"line": n, "edge": "end"}). The rules are
    checked wherever a beat or a window starts or ends, with the props held
    there; the beats must then be timed by line cues too."""
    out, windows = [], []
    for k, item in enumerate(held):
        where = f'.held_props[{k}]'
        if not isinstance(item, dict):
            out.append((where, 'each held prop must be an object'))
            continue
        bounds = []
        for key, default in zip(WINDOW, ((0, 0), (lines + 1, 0))):
            if key not in item:
                bounds.append(default)
                continue
            pos = cue_position(item[key], lines)
            if pos is None:
                out.append((where, f'{key} must be a line cue: {{"line": n}} or {{"line": n, "edge": "end"}}, n from 1 to {lines}'))
            bounds.append(pos)
        base = {x: v for x, v in item.items() if x not in WINDOW}
        out += [(where, message) for _, message in held_issues([base], [], ('stand',))]
        if None not in bounds and bounds[1] <= bounds[0]:
            out.append((where, 'until must come after from'))
        windows.append((k, base, *bounds))
    if out:
        return list(dict.fromkeys(out))
    beats = [b for b in actor.get('beats', []) if isinstance(b, dict)] if isinstance(actor.get('beats'), list) else []
    marks = [cue_position(b.get('at'), lines) for b in beats]
    if None in marks:
        return [('', 'held_props with from/until need every beat timed by a line cue ({"at": {"line": n}})')]
    for point in sorted({(0, 0), *marks, *(w[2] for w in windows), *(w[3] for w in windows)}):
        act, kind = actor.get('action', 'idle'), actor.get('posture', 'stand')
        for b, mark in zip(beats, marks):
            if mark <= point:
                act, kind = b.get('action', 'idle'), b.get('posture', kind)
        active = [(k, base) for k, base, lo, hi in windows if lo <= point < hi]
        found = held_issues([base for _, base in active], [act] if check_actions else [],
                            (kind,) if check_actions else ('stand',))
        for suffix, message in found:
            if suffix:
                suffix = f'.held_props[{active[int(suffix.split("[")[1].rstrip("]"))][0]}]'
            out.append((suffix, message))
    return list(dict.fromkeys(out))


def held_at(held, scene, t, cue_time):
    """The held props of one moment: a windowed prop between its cues."""
    if not timed(held):
        return held
    return [i for i in held
            if ('from' not in i or t >= cue_time(i['from'], scene)) and ('until' not in i or t < cue_time(i['until'], scene))]
