"""V0.5.1 seats: where a standardized character sits on, or lies on, a prop.

Measured once on the approved prop art, as fractions of the full image that
render.static_place draws bottom-centre at the scene prop's x, y. Each entry
is pinned to the art's sha256: changed art must be measured again.

  sit:  (x, seat surface y, ground y below that point)
  lie:  (x, y of the sleeping surface centre, line angle in radians,
         usable length as a share of the image height)
  front: the side the seat opens to when the art is not mirrored; a seated
         side-view character faces that way. None: either side.
"""
SEATS = {
    'prop_chair': {
        'file': 'props/general/prop_chair.png', 'size': (306, 449),
        'sha256': '4e8e722725d554ec71dea515e9e6c9ba80114a8d0b3e623927d25830cdc6f7eb',
        'front': 'left',
        'sit': (165 / 306, 215 / 449, 404 / 449),
    },
    'prop_charpai': {
        'file': 'props/general/prop_charpai.png', 'size': (481, 346),
        'sha256': '8ffda5698efa13809f483d56201ab6fb0ad51d4eff7681370f883934829d7ae4',
        'front': None,
        'sit': (285 / 481, 146 / 346, 285 / 346),
        'lie': (237 / 481, 104 / 346, -.20, .94),
    },
}
SEAT_PROPS = tuple(SEATS)
MAX_SLEEPER = 1.05       # a sleeper may be this much longer than the bed's usable length


def check_art(reg):
    """Problems with the measured seat art (registry entry or file changed)."""
    import hashlib
    problems = []
    for pid, s in SEATS.items():
        try:
            e = reg.entry(pid)
            path = reg.safe_path(e['file'])
            if e['file'] != s['file'] or hashlib.sha256(path.read_bytes()).hexdigest() != s['sha256']:
                problems.append(f'{pid}: art changed after its seat was measured; measure seating.py again')
        except (KeyError, ValueError, OSError) as exc:
            problems.append(f'{pid}: {exc}')
    return problems


def find_seat(scene, ref):
    """The scene prop a character sits on: a prop with that id, or the only
    prop of that asset."""
    props = [p for p in scene.get('props', []) if isinstance(p, dict)]
    by_id = [p for p in props if p.get('id') == ref]
    if len(by_id) == 1:
        return by_id[0]
    by_asset = [p for p in props if p.get('asset') == ref]
    if len(by_asset) == 1 and not by_id:
        return by_asset[0]
    if len(by_asset) > 1:
        raise ValueError(f'seat {ref!r}: several {ref} props in the scene; give the prop an id and use it')
    raise ValueError(f'seat {ref!r}: no such prop in this scene')


def geometry(item, width, height):
    """Screen geometry of a seat prop placed like render.static_place.
    Returns the sit point, the ground below it, the facing a seated side-view
    character needs, and the sleeping line (or None)."""
    s = SEATS.get(item.get('asset'))
    if s is None:
        raise ValueError(f"{item.get('asset')}: not a measured seat (seats: {', '.join(SEAT_PROPS)})")
    w, h = s['size']
    hh = max(1, round(height * item['height']))
    sw = max(1, round(w * hh / h))
    left = round(width * item['x']) - sw // 2
    top = round(height * item['y']) - hh
    mirrored = item.get('facing', 'right') == 'left'

    def at(fx, fy):
        return left + (1 - fx if mirrored else fx) * sw, top + fy * hh

    sx, sy = at(s['sit'][0], s['sit'][1])
    gy = at(s['sit'][0], s['sit'][2])[1]
    front = s['front']
    if front and mirrored:
        front = 'right' if front == 'left' else 'left'
    lie = None
    if 'lie' in s:
        lx, ly = at(s['lie'][0], s['lie'][1])
        lie = (lx, ly, -s['lie'][2] if mirrored else s['lie'][2], s['lie'][3] * hh)
    return {'sit': (sx, sy), 'ground': gy, 'front': front, 'lie': lie, 'prop_height': hh}


def seat_params(geo, actor_px, body_height, facing):
    """Seat tuple for skeleton_rig (source pixels of the character's side
    view): seat height, sleeping-line offset from the sprite anchor and its
    angle. actor_px: the character's height on screen."""
    k = body_height / max(1, actor_px)
    sign = 1. if facing == 'right' else -1.
    seat_h = (geo['ground'] - geo['sit'][1]) * k
    if geo['lie'] is None:
        return (round(seat_h, 2), 0., 0., 0.)
    lx, ly, ang, _ = geo['lie']
    return (round(seat_h, 2), round((lx - geo['sit'][0]) * k * sign, 2), round((ly - geo['ground']) * k, 2),
            round(ang * sign, 4))


def validate(geo, posture, facing, view, actor_px):
    """Story problems a seat cannot support, as plain messages."""
    out = []
    if view != 'side':
        out.append('sitting and sleeping are drawn in the side view only; set character_view "side"')
    if posture == 'sit' and geo['front'] and facing != geo['front']:
        out.append(f"this seat opens to the {geo['front']}: set the character's facing to "
                   f"\"{geo['front']}\" or mirror the seat with facing")
    if posture == 'sleep':
        if geo['lie'] is None:
            out.append('this seat has no sleeping surface; use a charpai')
        elif actor_px > geo['lie'][3] * MAX_SLEEPER:
            out.append(f"the bed is too short for the sleeper: make the bed at least "
                       f"{actor_px / geo['lie'][3] / MAX_SLEEPER:.2f} times taller than now, or the character smaller")
    seat_ratio = (geo['ground'] - geo['sit'][1]) / max(1, actor_px)
    if not .08 <= seat_ratio <= .55:
        out.append(f'seat height is {seat_ratio:.2f} of the character height; keep it between 0.08 and 0.55 '
                   '(change the seat or character height)')
    return out




def story_issues(actor, scene, caps, frame=(960, 540)):
    """Posture, seat and action-view problems of one standardized character
    in a scene, as [(location suffix, message)]. Checked before rendering."""
    from cartoon.skeleton.skeleton_motion import POSTURES, posture_allows
    W, H = frame
    out = []
    view, facing = actor.get('character_view', 'side'), actor.get('facing', 'right')
    px = round(H * actor.get('height', .5))
    x, y = actor.get('x', .5), actor.get('y', .9)

    def check(where, p, st, at_x):
        if p not in POSTURES:
            out.append((where, f'posture must be one of {list(POSTURES)}'))
            return
        if p == 'stand':
            return
        views = caps.get('postures', {}).get(p, [])
        if view not in views:
            out.append((where, f'posture {p} is drawn only in the {"/".join(views) or "no"} view; set character_view'))
            return
        if not st:
            out.append((where, f'posture {p} needs a seat: the id (or asset) of a {"/".join(SEAT_PROPS)} prop in this scene'))
            return
        try:
            item = find_seat(scene, st)
            geo = geometry(item, W, H)
        except (ValueError, KeyError, TypeError) as exc:
            out.append((where, str(exc)))
            return
        if item.get('layer', 'behind') != 'behind':
            out.append((where, 'a seat prop must be drawn behind the character: set its layer to "behind"'))
        out.extend((where, m) for m in validate(geo, p, facing, view, px))
        if abs(at_x - geo['sit'][0] / W) > .06 or abs(y - geo['ground'] / H) > .05:
            out.append((where, f"the character must be at the seat first: x about {geo['sit'][0] / W:.2f}, "
                               f"y about {geo['ground'] / H:.2f}"))

    def action_ok(where, act, posture):
        if not posture_allows(posture, act):
            out.append((where, f'{act} cannot be played while in posture {posture}'))
        elif view != 'auto' and view not in caps.get('action_views', {}).get(act, [view]):
            out.append((where, f'{act} is drawn only in the {"/".join(caps["action_views"][act])} view'))

    cur = actor.get('posture', 'stand')
    seat = actor.get('seat') if cur != 'stand' else None
    check('', cur, seat, x)
    action_ok('', actor.get('action', 'idle'), cur)
    beats = actor.get('beats') if isinstance(actor.get('beats'), list) else []
    for k, b in enumerate(beats):
        if not isinstance(b, dict):
            continue
        where = f'.beats[{k}]'
        p = b.get('posture', cur)
        st = b.get('seat', seat) if p != 'stand' else None
        if (p, st) != (cur, seat):
            if p != 'stand' and cur != 'stand' and st != seat:
                out.append((where, 'stand up (posture "stand") before moving to another seat'))
            check(where, p, st, x)
            cur, seat = p, st
        action_ok(where, b.get('action', 'idle'), cur)
        if 'end_x' in b:
            if cur != 'stand':
                out.append((where, 'stand up (posture "stand") before walking or running'))
            x = b['end_x']
    return out
