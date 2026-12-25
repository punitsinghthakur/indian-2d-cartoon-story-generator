"""V0.5.2b: picking up, putting down and handing over props for standardized
characters (renderer skeleton_rig), on the prop_tracks single-owner model.

A track's states say where the prop is from a scene fraction on: resting on
the ground ({"ground": {"x", "y"}}, the prop's bottom centre: a floor or a
table top) or in a character's hand ({"actor": id, "hand": lead|other|both}).
At every change the prop is touched where it is:
  - picking up and putting down, the character's pick beat takes the hand to
    the prop's grip point, bending only as far as that point needs;
  - handing over, both characters' give beats bring the passing hands to one
    point, halfway between their natural offering hands.
Nothing floats: contact_rows measures both sides of every change on the
rendered poses. The prop keeps one size in the whole scene: its size in the
hand of the first character who holds it (grip data held_height).
"""
import math
from functools import lru_cache

from PIL import Image

PICK, GIVE = 'pick', 'give'
TOLERANCE = .009          # allowed contact gap, share of the frame height (at least 3 px)
TRANSFER_VIEW = 'side'    # pick is drawn from the side only; hand-overs too


def actor_id(a):
    return a.get('id', a.get('asset'))


def scene_actors(scene):
    return {actor_id(a): a for a in scene.get('actors', []) if isinstance(a, dict)}


def _entry(reg, asset):
    try:
        return reg.resolve(asset) if isinstance(asset, str) else None
    except (KeyError, ValueError):
        return None


def is_skeleton_track(track, actors, reg):
    """A track owned (in any state) by a standardized character; a track
    nobody owns yet belongs here when the whole cast is standardized."""
    if not isinstance(track, dict) or not isinstance(track.get('states'), list):
        return False
    owned = False
    for st in track['states']:
        if isinstance(st, dict) and 'actor' in st:
            owned = True
            a = actors.get(st['actor'])
            e = _entry(reg, a.get('asset')) if isinstance(a, dict) else None
            if e and e['renderer'] == 'skeleton_rig':
                return True
    if owned:
        return False
    kinds = {(_entry(reg, a.get('asset')) or {}).get('renderer') for a in actors.values() if isinstance(a, dict)}
    return kinds == {'skeleton_rig'}


def tracks(scene, reg):
    """[(index, track)] of the scene's standardized-character tracks."""
    tr = scene.get('prop_tracks', [])
    if not isinstance(tr, list):
        return []
    actors = scene_actors(scene)
    return [(i, t) for i, t in enumerate(tr) if is_skeleton_track(t, actors, reg)]


def changes(track):
    """[(state index, old state, new state)] of a track."""
    s = track['states']
    return [(j, s[j - 1], s[j]) for j in range(1, len(s))]


def reference(track, actors):
    """The first character who holds the prop: its size in that hand is the
    prop's size in the whole scene."""
    return next(actors[s['actor']] for s in track['states'] if 'actor' in s)


def size_factor(track, actor, actors):
    return round(reference(track, actors)['height'] / actor['height'], 3)


def hold_entry(track, state, actors, reg):
    """The sprite hold entry (skeleton_rig.hold_items) for an owner state."""
    pid = reg.entry(track['asset'])['id']
    k = size_factor(track, actors[state['actor']], actors)
    return (pid, state['hand']) if k == 1. else (pid, state['hand'], k)


def active_state(track, t, duration):
    current = track['states'][0]
    for s in track['states'][1:]:
        if t + 1e-9 < s['at'] * duration:
            break
        current = s
    return current


def held_now(actor, scene, t, reg=None):
    """Hold entries of the track props a character has at time t."""
    from cartoon.catalog.asset_registry import registry
    reg = reg or registry()
    ident = actor_id(actor)
    actors = scene_actors(scene)
    out = []
    for _, tr in tracks(scene, reg):
        st = active_state(tr, t, scene['duration'])
        if st.get('actor') == ident:
            out.append(hold_entry(tr, st, actors, reg))
    return out


# Beats ---------------------------------------------------------------------
def beat_windows(actor, scene):
    """[(action, start, end)] in seconds: the beats as choreography.beat_pose
    plays them (before the first beat the character idles)."""
    from cartoon.story.choreography import cue_time
    beats = [b for b in actor.get('beats') or [] if isinstance(b, dict)]
    d = scene['duration']
    times = [cue_time(b['at'], scene) for b in beats]
    out = [('idle', 0., times[0])] if beats and times[0] > 0 else []
    for i, (b, start) in enumerate(zip(beats, times)):
        out.append((b.get('action', 'idle'), start, times[i + 1] if i + 1 < len(times) else d))
    return out


def beat_window(actor, scene, t):
    """(action, start, end) of the beat playing at t, or None."""
    for act, start, end in beat_windows(actor, scene):
        if start <= t < end or (end == scene['duration'] and t >= start):
            return act, start, end
    return None


def full_window(start, end):
    """Seconds in which a pick or give beat is fully done (beat_pose ramp)."""
    ramp = min(.32, max(.001, (end - start) * .20))
    return start + ramp, end - ramp


# Geometry: rig source pixels <-> frame pixels -------------------------------
def placement(params, x, bob, actor_y, width, frame_h):
    """Exactly how render.draw_frame puts a skeleton sprite in the frame."""
    from cartoon.skeleton import skeleton_rig as sk
    name, view, height, facing = params[:4]
    posture = params[10]
    v = sk.view_of(name, view)
    s = height / v['body_height']
    ox, size = sk.margin(v, posture)
    W, H = max(1, round(size[0] * s)), max(1, round(size[1] * s))
    ax, ay = round((sk.PAD + ox + v['anchor_x']) * s), round((sk.PAD + v['ground']) * s)
    mirror = view == 'side' and facing == 'left'
    if mirror:
        ax = W - ax
    return {'size': size, 'W': W, 'H': H, 'mirror': mirror,
            'left': round(width * x) - ax, 'top': round(frame_h * (actor_y + bob)) - ay}


def to_frame(pl, p):
    from cartoon.skeleton.skeleton_rig import PAD
    cx = (p[0] + PAD) * pl['W'] / pl['size'][0]
    cy = (p[1] + PAD) * pl['H'] / pl['size'][1]
    if pl['mirror']:
        cx = pl['W'] - cx
    return (pl['left'] + cx, pl['top'] + cy)


def to_source(pl, q):
    from cartoon.skeleton.skeleton_rig import PAD
    cx, cy = q[0] - pl['left'], q[1] - pl['top']
    if pl['mirror']:
        cx = pl['W'] - cx
    return (cx * pl['size'][0] / pl['W'] - PAD, cy * pl['size'][1] / pl['H'] - PAD)


def _normal(actor, reg):
    return {**actor, 'asset': reg.entry(actor['asset'])['id'], 'id': actor_id(actor)}


def parameters(actor, t, scene, width, frame_h, reg, reach=True):
    """(x, params, bob) of a character at time t, as the renderer draws it."""
    from cartoon.story.choreography import skeleton_parameters
    a = _normal(actor, reg)
    hh = round(frame_h * a['height'])
    x, _, params, bob = skeleton_parameters(a, t, scene, hh, width, frame_h, with_reach=reach)
    return x, params, bob


def offer(actor, t, scene, width, frame_h, reg):
    """A character's natural open-hand give: (shoulder, palm, arm length to
    the palm centre), in frame pixels."""
    from cartoon.skeleton import skeleton_rig as sk
    from cartoon.skeleton.skeleton_motion import lead_side
    x, p, bob = parameters(actor, t, scene, width, frame_h, reg, reach=False)
    name, view = p[0], p[1]
    side = lead_side(view)
    pose = sk.solve_pose(name, view, GIVE, 0, sk.AMOUNTS, (0, 0), p[10], p[11], ())
    pl = placement(p, x, bob, actor['y'], width, frame_h)
    J = sk.view_of(name, view)['joints']
    S, E, W = (J[f'{k}_{side}'] for k in ('shoulder', 'elbow', 'wrist'))
    arm = math.dist(S, E) + math.dist(E, W) + sk.PALM * sk.hand_length(name, view, side)
    return (to_frame(pl, pose['arms'][side][1][0]), to_frame(pl, sk.palm(name, view, pose, side)[0]),
            arm * pl['W'] / pl['size'][0])


def meeting_point(a, b):
    """Where two characters pass a prop: the gap between their shoulders is
    split by arm length (each arm reaches the same share of its length), at
    the height between their offering hands, weighted the same way."""
    (sa, pa, la), (sb, pb, lb) = a, b
    k = la / (la + lb)
    return (sa[0] + (sb[0] - sa[0]) * k, pa[1] + (pb[1] - pa[1]) * k)


@lru_cache(maxsize=64)
def resting(prop_id, height):
    """A prop drawn standing on a surface at a frame height, and its grip
    point on that image."""
    from cartoon.skeleton import prop_grip
    im, g = prop_grip.cutout(prop_id)
    w = max(1, round(im.width * height / im.height))
    return im.resize((w, height), Image.Resampling.LANCZOS), (g[0] * w / im.width, g[1] * height / im.height)


def ground_prop(track, state, scene, width, frame_h, reg):
    """(image, top-left, grip point) of a prop resting on the ground."""
    from cartoon.skeleton import prop_grip
    pid = reg.entry(track['asset'])['id']
    ref = reference(track, scene_actors(scene))
    h = max(1, round(prop_grip.approved(pid)['held_height'] * round(frame_h * ref['height'])))
    im, g = resting(pid, h)
    left = round(width * state['ground']['x']) - im.width // 2
    top = round(frame_h * state['ground']['y']) - im.height
    return im, (left, top), (left + g[0], top + g[1])


_POINTS = {}


def contact_point(scene, i, j, width, frame_h, reg):
    """Frame point where the prop is passed at change j of track i."""
    key = (id(scene), i, j, width, frame_h)
    hit = _POINTS.get(key)
    if hit and hit[0] is scene:
        return hit[1]
    tr = scene['prop_tracks'][i]
    old, new = tr['states'][j - 1], tr['states'][j]
    t = new['at'] * scene['duration']
    if 'ground' in old or 'ground' in new:
        p = ground_prop(tr, old if 'ground' in old else new, scene, width, frame_h, reg)[2]
    else:
        actors = scene_actors(scene)
        p = meeting_point(offer(actors[old['actor']], t, scene, width, frame_h, reg),
                          offer(actors[new['actor']], t, scene, width, frame_h, reg))
    if len(_POINTS) > 256:
        _POINTS.clear()
    _POINTS[key] = (scene, p)
    return p


def reach_for(actor, scene, t, params, x, bob, width, frame_h, reg=None):
    """Sprite reach (hand, grip, x, y) for a pick or give beat that takes,
    puts down or hands over a track prop; None otherwise."""
    from cartoon.catalog.asset_registry import registry
    from cartoon.skeleton import prop_grip
    reg = reg or registry()
    win = beat_window(actor, scene, t)
    if not win or win[0] not in (PICK, GIVE):
        return None
    _, start, end = win
    ident = actor_id(actor)
    for i, tr in tracks(scene, reg):
        for j, old, new in changes(tr):
            tc = new['at'] * scene['duration']
            if not start <= tc < end:
                continue
            mine = old if old.get('actor') == ident else new if new.get('actor') == ident else None
            if mine is None:
                continue
            q = to_source(placement(params, x, bob, actor['y'], width, frame_h),
                          contact_point(scene, i, j, width, frame_h, reg))
            pid = reg.entry(tr['asset'])['id']
            r = (mine['hand'], prop_grip.approved(pid)['grip'], round(q[0] * 4) / 4, round(q[1] * 4) / 4)
            if win[0] == PICK:
                r += (pick_crouch(params[0], params[1], pid, mine['hand'], r[2], r[3]),)
            return r
    return None


CROUCH_STEP = .02     # body heights


REACHED = .004       # a grip point this close (body heights) is reached


@lru_cache(maxsize=256)
def pick_crouch(name, view, prop_id, hand, x, y):
    """Least extra hip drop (characters with legs: the knees bend) that lets
    a pick reach a grip point. The hips never sink below the knees (the legs
    would fold the wrong way); a long garment does not crouch."""
    from cartoon.skeleton import skeleton_rig as sk
    from cartoon.skeleton.skeleton_motion import PICK_CROUCH
    if sk.rig_of(name)['body_type'] != 'legs':
        return 0.
    grip = sk.grip_of(prop_id)['grip']
    near = REACHED * sk.view_of(name, view)['body_height']
    best = 0.
    for k in range(round(PICK_CROUCH / CROUCH_STEP) + 1):
        c = round(k * CROUCH_STEP, 3)
        pose = sk.solve_pose(name, view, PICK, 0, sk.AMOUNTS, (0, 0), ('stand', 0), None, (), (hand, grip, x, y, c))
        if any(leg[0] == 'chain' and leg[2][0][1] > leg[2][1][1] for leg in pose['legs'].values()):
            break                       # hip below the knee
        best = c
        if math.dist(sk.prop_socket(name, view, pose, prop_id, hand)[0], (x, y)) <= near:
            return c
    return best


# Checks ----------------------------------------------------------------------
def _fraction(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and lo <= v <= hi


def schema_issues(scene, reg):
    """[(location, message)] for standardized-character tracks, before any
    geometry: states, owners, hands, the beats at each change, free hands."""
    from cartoon.skeleton import prop_grip
    out = []
    actors = scene_actors(scene)
    d = scene.get('duration')
    for i, tr in tracks(scene, reg):
        key = f'prop_tracks[{i}]'
        ent = _entry(reg, tr.get('asset'))
        r = prop_grip.approved(ent['id']) if ent else None
        if r is None:
            out.append((key, f'{tr.get("asset")} has no approved grip; run tools/grip_prop.py estimate and approve'))
            continue
        if not r['upright']:
            out.append((key, 'only props that stay upright in the hand can be picked up or handed over yet'))
        if 'height' in tr:
            out.append((key, 'standardized characters size a prop from its grip data: remove height'))
        states = tr['states']
        if len(states) < 2:
            out.append((key, 'at least two states are needed'))
            continue
        prev = -1
        bad = False
        for j, st in enumerate(states):
            p = f'{key}.states[{j}]'
            if not isinstance(st, dict):
                out.append((p, 'each state must be an object'))
                bad = True
                continue
            at = st.get('at')
            if not _fraction(at, 0, .99) or at <= prev or (j == 0 and at != 0):
                out.append((p, 'times must start at 0 and grow, as scene fractions below .99'))
                bad = True
            else:
                prev = at
            if 'ground' in st:
                g = st['ground']
                if set(st) != {'at', 'ground'} or not isinstance(g, dict) or set(g) != {'x', 'y'} or not all(_fraction(g.get(k), 0, 1) for k in 'xy'):
                    out.append((p, 'a ground state is {"at", "ground": {"x", "y"}}: the bottom centre of the resting prop'))
                    bad = True
                continue
            a = actors.get(st.get('actor'))
            e = _entry(reg, a.get('asset')) if a else None
            if set(st) != {'at', 'actor', 'hand'} or not e or e['renderer'] != 'skeleton_rig':
                out.append((p, 'an owner state is {"at", "actor", "hand"} naming a standardized character of this scene'))
                bad = True
                continue
            if st['hand'] not in prop_grip.HANDS:
                out.append((p, f'hand must be one of {prop_grip.HANDS}'))
                bad = True
            elif st['hand'] == 'both' and r['grip'] != 'support':
                out.append((p, 'only a prop held from below (support grip) can take both hands'))
                bad = True
            if a.get('walk_path') or not a.get('beats'):
                out.append((p, f'{st["actor"]} needs beats (not walk_path) to pick up, put down or hand over props'))
                bad = True
            if a.get('character_view', 'side') != TRANSFER_VIEW:
                out.append((p, f'{st["actor"]}: props are picked up and handed over in the side view'))
                bad = True
        if bad or not isinstance(d, (int, float)):
            continue
        for j, old, new in changes(tr):
            p = f'{key}.states[{j}]'
            tc = new['at'] * d
            if 'ground' in old and 'ground' in new:
                out.append((p, 'a prop cannot move by itself from one ground place to another'))
                continue
            if 'ground' not in old and 'ground' not in new and old['actor'] == new['actor']:
                out.append((p, 'moving a prop to the other hand of the same character is not supported yet'))
                continue
            if 'ground' not in old and 'ground' not in new:
                who, need = (old['actor'], new['actor']), GIVE
            else:
                who, need = ((new if 'ground' in old else old)['actor'],), PICK
            for ident in who:
                win = beat_window(actors[ident], scene, tc)
                verb = 'hand it over' if need == GIVE else 'pick it up' if 'ground' in old else 'put it down'
                if not win or win[0] != need:
                    out.append((p, f'{ident} needs a {need} beat playing at {new["at"]} to {verb}'))
                    continue
                lo, hi = full_window(win[1], win[2])
                if not lo <= tc <= hi:
                    out.append((p, f'{ident}: at {new["at"]} the {need} is not fully done; put this change between {lo / d:.3f} and {hi / d:.3f}'))
        out += _hand_issues(scene, reg, actors, i, tr, key)
    return out


def _hand_issues(scene, reg, actors, i, tr, key):
    """Free-hand rules (prop_grip.held_issues) beat by beat for the owners
    of track i, with their other props; the prop being passed in a beat does
    not count against that beat's pick or give."""
    from cartoon.skeleton import prop_grip
    from cartoon.story.choreography import posture_at
    out = []
    d = scene['duration']
    owners = {s['actor'] for s in tr['states'] if 'actor' in s}
    for ident in sorted(owners):
        a = actors[ident]
        static = [{**h, 'asset': (_entry(reg, h.get('asset')) or {}).get('id', h.get('asset'))}
                  for h in a.get('held_props', []) if isinstance(h, dict)]
        for act, start, end in beat_windows(a, scene):
            kinds = {posture_at(a, t, scene)[0] for t in (start, (start + end) / 2, max(start, end - 1e-3))}
            held = list(static)
            for k, other in tracks(scene, reg):
                times = [start] + [s['at'] * d for s in other['states'] if start < s['at'] * d < end]
                passed = any(start <= s['at'] * d < end for s in other['states'][1:]) and act in (PICK, GIVE)
                for t in times:
                    st = active_state(other, t, d)
                    if st.get('actor') == ident and not passed:
                        item = {'asset': reg.entry(other['asset'])['id'], 'hand': st['hand']}
                        if item not in held:
                            held.append(item)
            for _, message in prop_grip.held_issues(held, [act], kinds):
                out.append((key, f'{ident} ({act} at {start / d:.2f}): {message}'))
    return list(dict.fromkeys(out))


def contact_rows(scene, width, frame_h, reg=None):
    """Measure every change on the drawn poses: the prop's grip point in the
    old place and in the new one must meet. Raises ValueError otherwise."""
    from cartoon.catalog.asset_registry import registry
    reg = reg or registry()
    d = scene['duration']
    tol = max(3., frame_h * TOLERANCE)
    rows = []
    for i, tr in tracks(scene, reg):
        for j, old, new in changes(tr):
            tc = new['at'] * d
            target = contact_point(scene, i, j, width, frame_h, reg)
            ends = [_end(scene, i, j, st, before, width, frame_h, reg) for st, before in ((old, True), (new, False))]
            if 'ground' not in old and 'ground' not in new:
                _check_pair(scene, i, old['actor'], new['actor'], tc, width, frame_h, reg)
            for st, q in zip((old, new), ends):
                miss = math.dist(q, target)
                if miss > tol:
                    who = st.get('actor', 'ground')
                    raise ValueError(f'Track {i} at {new["at"]}: {who} cannot reach the prop '
                                     f'({miss:.1f}px away){_advice(scene, i, j, st, q, target, width, frame_h, reg)}')
            gap = math.dist(*ends)
            if gap > tol:
                raise ValueError(f'Track {i} contact mismatch at {new["at"]}: {gap:.1f}px > {tol:.1f}px')
            rows.append({'track': i, 'at': new['at'], 'source': old.get('actor', 'ground'),
                         'destination': new.get('actor', 'ground'), 'gap_px': round(gap, 3), 'tolerance_px': round(tol, 3)})
    return rows


HANDOVER_GAP = (.45, .80, .97)   # shoulder gap / both arm lengths: closest, comfortable, farthest


def _place(actor, t, scene):
    """The beat whose end_x puts the character where it stands at time t
    (its last walk before t), or None when its x does, with that value."""
    from cartoon.story.choreography import cue_time
    k = None
    for n, b in enumerate(actor.get('beats') or []):
        if cue_time(b['at'], scene) > t:
            break
        if 'end_x' in b:
            k = n
    return (k, actor['beats'][k]['end_x']) if k is not None else (None, actor['x'])


def _where(actor, t, scene, x):
    """Advice text naming the field to change so the character stands at x."""
    k = _place(actor, t, scene)[0]
    return f'x {x:.3f}' if k is None else f'x {x:.3f} (end_x of its walk at {actor["beats"][k]["at"]})'


def _moved(scene, ident, t, x):
    """A copy of the scene with the character standing at x at time t."""
    def move(a):
        k = _place(a, t, scene)[0]
        if k is None:
            return {**a, 'x': x}
        beats = [dict(b) for b in a['beats']]
        beats[k]['end_x'] = x
        return {**a, 'beats': beats}
    return {**scene, 'actors': [move(a) if actor_id(a) == ident else a for a in scene['actors']]}


def _check_pair(scene, i, giver, taker, t, width, frame_h, reg):
    """Two characters handing over must face each other and stand at a
    distance their arms can bridge (not inside each other's reach)."""
    actors = scene_actors(scene)
    offers = {k: offer(actors[k], t, scene, width, frame_h, reg) for k in (giver, taker)}
    xs = {k: parameters(actors[k], t, scene, width, frame_h, reg, reach=False) for k in (giver, taker)}
    for me, you in ((giver, taker), (taker, giver)):
        facing = 'right' if xs[you][0] > xs[me][0] else 'left'
        if xs[me][1][3] != facing:
            raise ValueError(f'Track {i}: {me} must face {you} ({facing}) to hand over the prop')
    (sa, _, la), (sb, _, lb) = offers[giver], offers[taker]
    share = abs(sb[0] - sa[0]) / (la + lb)
    lo, ideal, hi = HANDOVER_GAP
    if not lo <= share <= hi:
        # Move one character (a standing one: a seated one stays on its seat)
        # so the shoulders are a comfortable distance apart.
        from cartoon.story.choreography import posture_at
        standing = [k for k in (taker, giver) if posture_at(actors[k], t, scene)[0] == 'stand']
        how = 'close' if share < lo else 'far apart'
        if not standing:
            raise ValueError(f'Track {i}: {giver} and {taker} sit too {how} to hand over; move a seat')
        who = standing[0]
        toward = (sa if who == taker else sb)[0] - (sb if who == taker else sa)[0]
        x = _place(actors[who], t, scene)[1] + math.copysign((share - ideal) * (la + lb), toward) / width
        raise ValueError(f'Track {i} at {t / scene["duration"]:.3f}: {giver} and {taker} are too {how} '
                         f'to hand over; put {who} near {_where(actors[who], t, scene, x)}')


def _end(scene, i, j, st, before, width, frame_h, reg):
    """Frame point of the prop's grip at change j of track i, on one side
    of the change: resting on the ground, or in the old (before) or new
    owner's hand as that character is drawn at that moment."""
    from cartoon.skeleton import skeleton_rig as sk
    tr = scene['prop_tracks'][i]
    if 'ground' in st:
        return ground_prop(tr, st, scene, width, frame_h, reg)[2]
    old, new = tr['states'][j - 1], tr['states'][j]
    actors = scene_actors(scene)
    a = actors[st['actor']]
    x, p, bob = parameters(a, new['at'] * scene['duration'], scene, width, frame_h, reg)
    need = GIVE if 'ground' not in old and 'ground' not in new else PICK
    if p[4] != need or p[6] != sk.AMOUNTS:
        raise ValueError(f'Track {i}: {st["actor"]} is not fully in {need} at {new["at"]}')
    if len(p) < 14:
        raise ValueError(f'Track {i}: {st["actor"]} does not reach for the prop at {new["at"]}')
    entry = hold_entry(tr, st, actors, reg)
    hold = tuple(sorted(set(p[12]) | {entry})) if before else p[12]
    pose = sk.solve_pose(p[0], p[1], p[4], p[5], p[6], p[7], p[10], p[11], hold, p[13])
    return to_frame(placement(p, x, bob, a['y'], width, frame_h),
                    sk.prop_socket(p[0], p[1], pose, reg.entry(tr['asset'])['id'], st['hand'])[0])


def _advice(scene, i, j, st, q, target, width, frame_h, reg):
    """A placement that works, for the preflight message: the character is
    moved and its pose solved again until the hand reaches the prop."""
    tr = scene['prop_tracks'][i]
    old, new = tr['states'][j - 1], tr['states'][j]
    actors = scene_actors(scene)
    ident = st['actor']
    t = new['at'] * scene['duration']
    x0 = _place(actors[ident], t, scene)[1]
    if 'ground' not in old and 'ground' not in new:
        return f'; move {ident} nearer: {_where(actors[ident], t, scene, x0 + 2 * (target[0] - q[0]) / width)}'
    g = (old if 'ground' in old else new)['ground']
    tol = max(3., frame_h * TOLERANCE) / 2
    x = x0
    for _ in range(12):
        x += (target[0] - q[0]) / width
        try:
            q = _end(_moved(scene, ident, t, x), i, j, st, 'ground' in new, width, frame_h, reg)
        except ValueError:
            return ''
        if math.dist(q, target) <= tol:
            return (f'; stand {ident} near {_where(actors[ident], t, scene, x)}, '
                    f'or put the prop at x {g["x"] - (x - x0):.3f}')
    from cartoon.skeleton import skeleton_rig as sk
    if sk.rig_of(reg.entry(actors[ident]['asset'])['id'])['body_type'] != 'legs':
        return f'; {ident} cannot bend that low (a long garment does not crouch): put the prop higher, on a table or a ledge, or let a character with legs pick it up'
    return f'; {ident} cannot crouch that low: put the prop higher, on a table or a ledge'
