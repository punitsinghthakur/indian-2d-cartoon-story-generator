"""V0.5.0 runtime for auto-rigged standardized characters (renderer skeleton_rig).

One engine draws every character made by auto_rig.py: limb chains are skinned
across the elbow/knee with the measured-rig mesh code (rigging.chain), the
torso/head/feet are rigid parts about their inferred pivots, and the face uses
the character's own mouth and eye sprites. Approved rigs are loaded from
assets/rig_characters/*/rig.json; every part is hash-pinned.
"""
from functools import lru_cache
from pathlib import Path
import hashlib, json, math
import numpy as np
from PIL import Image, ImageOps

from rigging import PAD, add, sub, rot, length, angle, chain, rigid, solve, alpha_connected_fraction, joint_overlap
import standard_character as sc
import skeleton_motion as motion

ASSETS = Path(__file__).resolve().parent / 'assets'
RIGS = {}            # id -> (rig, folder)
PHASES, AMOUNTS = 48, 16
TILT_STEPS, NOD_STEPS = 5, 4
CONNECTED = .985


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_files(rig, folder):
    folder = Path(folder)
    if _sha(folder / 'character.json') != rig['manifest_sha256']:
        raise ValueError(f"{rig['id']}: character.json changed after rigging; run auto-rig again")
    for view, v in rig['views'].items():
        for name, p in v['parts'].items():
            path = folder / p['file']
            if not path.is_file() or _sha(path) != p['sha256']:
                raise ValueError(f"{rig['id']}/{view}/{name}: part art changed after rigging; run auto-rig and review again")


def read_rig(folder):
    rig = json.loads((Path(folder) / 'rig.json').read_text(encoding='utf-8'))
    if rig.get('schema') != 'skeleton_rig/1' or rig.get('id') != Path(folder).name:
        raise ValueError(f'{folder}: invalid rig.json')
    return rig


def install(rig, folder):
    """Make a rig drawable (approved rigs at import; drafts for review/QA)."""
    verify_files(rig, folder)
    RIGS[rig['id']] = (rig, Path(folder))
    clear_caches()


def uninstall(name):
    RIGS.pop(name, None)
    clear_caches()


PROBLEMS = {}        # id -> why an approved rig could not be loaded


def rig_sha(folder):
    return _sha(Path(folder) / 'rig.json')


def load_approved(root=ASSETS):
    """Install every approved rig. A changed or broken character is reported
    (PROBLEMS, registry inspect) instead of stopping other characters."""
    for path in sorted((Path(root) / sc.FOLDER).glob('*/rig.json')):
        try:
            rig = read_rig(path.parent)
            if rig.get('status') == 'approved' and rig['id'] not in RIGS:
                install(rig, path.parent)
        except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
            PROBLEMS[path.parent.name] = str(exc)
    return {k: v[0] for k, v in RIGS.items() if v[0].get('status') == 'approved'}


def rig_of(name):
    if name not in RIGS:
        raise ValueError(f'{name}: no installed skeleton rig')
    return RIGS[name][0]


def view_of(name, view):
    rig = rig_of(name)
    if view not in rig['views']:
        raise ValueError(f'{name}: no {view} view')
    return rig['views'][view]


@lru_cache(maxsize=32)
def parts(name, view):
    rig, folder = RIGS[name]
    out = {}
    for part, p in rig['views'][view]['parts'].items():
        with Image.open(folder / p['file']) as im:
            out[part] = im.convert('RGBA').copy()
    return out


def _segments(item):
    side = item.split('_', 1)[1]
    if item.startswith('arm_'):
        return [f'upper_arm_{side}', f'forearm_{side}', f'hand_{side}'], [f'shoulder_{side}', f'elbow_{side}', f'wrist_{side}']
    return [f'thigh_{side}', f'shin_{side}'], [f'hip_{side}', f'knee_{side}', f'ankle_{side}']


@lru_cache(maxsize=64)
def chain_image(name, view, item):
    """One limb image: distal parts below, parent part on top at each joint."""
    segs, _ = _segments(item)
    p = parts(name, view)
    out = Image.new('RGBA', p[segs[0]].size)
    for s in reversed(segs):
        out.alpha_composite(p[s])
    return out


def affine3(im, size, src, dst):
    """Map three source points onto three destination points (padded output)."""
    S = np.array([[x, y, 1.] for x, y in src])
    D = np.array([[x + PAD, y + PAD, 1.] for x, y in dst])
    # Output->source: solve D @ M = S for the 3x2 matrix M.
    M = np.linalg.solve(D, S)
    return im.transform(size, Image.Transform.AFFINE, (M[0, 0], M[1, 0], M[2, 0], M[0, 1], M[1, 1], M[2, 1]), Image.Resampling.BILINEAR)


def _stretch(a, b, a2, b2):
    """Third point keeping limb width while a->b becomes a2->b2."""
    u = sub(b, a); u2 = sub(b2, a2)
    n = (-u[1] / max(1e-6, length(u)) * 20, u[0] / max(1e-6, length(u)) * 20)
    n2 = (-u2[1] / max(1e-6, length(u2)) * 20, u2[0] / max(1e-6, length(u2)) * 20)
    return add(a, n), add(a2, n2)


def skirt_layer(im, size, waist, hem_y, dst_waist, sway):
    """Rigid garment translated to the waist, hem shifted sideways by sway."""
    if abs(sway) < .05:
        return rigid(im, size, waist, dst_waist)
    w, h = size
    dx, dy = dst_waist[0] - waist[0], dst_waist[1] - waist[1]
    ys = list(range(0, h, 12)) + [h]
    mesh = []
    for y0, y1 in zip(ys, ys[1:]):
        def src(x, y):
            k = max(0., min(1., (y - PAD - dy - waist[1]) / max(1., hem_y - waist[1])))
            k = k * k * (3 - 2 * k)
            return x - dx - sway * k, y - dy
        mesh.append(((0, y0, w, y1), src(0, y0) + src(0, y1) + src(w, y1) + src(w, y0)))
    padded = Image.new('RGBA', size)
    padded.alpha_composite(im, (PAD, PAD))
    return padded.transform(size, Image.Transform.MESH, mesh, Image.Resampling.BILINEAR)


def quant_head(head):
    return (round(max(-1., min(1., head[0])) * TILT_STEPS), round(max(0., min(1., head[1])) * NOD_STEPS))


def solve_pose(name, view, action, phase_i, amount_i, head_i=(0, 0)):
    """Posed joint positions and per-item transforms (source pixels)."""
    rig = rig_of(name)
    v = view_of(name, view)
    J = {k: tuple(p) for k, p in v['joints'].items()}
    body_type = rig['body_type']
    head = (head_i[0] / TILT_STEPS, head_i[1] / NOD_STEPS)
    m = motion.pose(view, body_type, action, phase_i / PHASES, amount_i / AMOUNTS, v, head)
    sides = sc.SIDES[view]
    R = m['root']
    feet = {}
    legs = {}
    if body_type == 'legs' and m['legs'] == 'ik':
        targets = {s: (J[f'ankle_{s}'][0] + m['feet'][s][0], J[f'ankle_{s}'][1] + m['feet'][s][1]) for s in sides}
        a = amount_i / AMOUNTS
        drop = 0.
        for s in sides:
            hip, knee, ankle = J[f'hip_{s}'], J[f'knee_{s}'], J[f'ankle_{s}']
            reach = length(sub(knee, hip)) + length(sub(ankle, knee)) - .6 * a
            t = targets[s]
            # Hips may sink (knees bend) but never rise past straight legs:
            # a planted foot must not be pulled off the ground (idle breath).
            drop = max(drop, t[1] - (hip[1] + R[1]) - math.sqrt(max(1., reach ** 2 - (t[0] - hip[0] - R[0]) ** 2)))
        R = (R[0], R[1] + drop + (.9 * a * v['body_height'] / motion.REFERENCE_HEIGHT if action == 'walk' else 0.))
        for s in sides:
            bones = (J[f'hip_{s}'], J[f'knee_{s}'], J[f'ankle_{s}'])
            legs[s] = ('chain', bones, solve(bones, add(bones[0], R), targets[s], -1))
            feet[s] = (J[f'ankle_{s}'], legs[s][2][2], m['feet'][s][2], targets[s], m['feet'][s][3])
    else:
        for s in sides:
            ankle = J[f'ankle_{s}']
            dst = (ankle[0] + m['feet'][s][0], ankle[1] + m['feet'][s][1])
            feet[s] = (ankle, dst, m['feet'][s][2], dst, m['feet'][s][3])
            if body_type == 'legs':
                hip = J[f'hip_{s}']
                legs[s] = ('stretch', (hip, ankle), (add(hip, R), dst))
    waist = J['waist']
    waist2 = add(waist, R)
    ta = m['torso']
    T = lambda p: add(waist2, rot(sub(p, waist), ta))
    neck2 = add(T(J['neck']), (0., m['head_dy']))
    arms = {}
    for s in sides:
        S, E, W = J[f'shoulder_{s}'], J[f'elbow_{s}'], J[f'wrist_{s}']
        du, dl = m['arms'][s]
        S2 = T(S)
        E2 = add(S2, rot(sub(E, S), ta + du))
        W2 = add(E2, rot(sub(W, E), ta + du + dl))
        arms[s] = ((S, E, W), (S2, E2, W2))
    return {'root': R, 'waist': (waist, waist2, ta), 'neck': (J['neck'], neck2, ta + m['head']),
            'arms': arms, 'legs': legs, 'feet': feet, 'skirt': m['skirt'], 'torso_point': T}


def part_transform(pose, part):
    """(pivot, dst, angle) rigid equivalent for attaching an accessory."""
    if part == 'head':
        return pose['neck']
    if part in ('torso', 'pelvis', 'skirt'):
        w, w2, ta = pose['waist']
        return (w, w2, ta if part == 'torso' else 0.)
    kind, side = part.rsplit('_', 1)
    if kind in ('upper_arm', 'forearm', 'hand'):
        (S, E, W), (S2, E2, W2) = pose['arms'][side]
        if kind == 'upper_arm':
            return (S, S2, angle(sub(E2, S2)) - angle(sub(E, S)))
        return (E, E2, angle(sub(W2, E2)) - angle(sub(W, E)))
    if kind == 'foot':
        f = pose['feet'][side]
        return (f[0], f[1], f[2])
    leg = pose['legs'][side]
    if leg[0] == 'chain':
        (a, b, c), (A, B, C) = leg[1], leg[2]
        return (a, A, angle(sub(B, A)) - angle(sub(b, a))) if kind == 'thigh' else (b, B, angle(sub(C, B)) - angle(sub(c, b)))
    (a, c), (A, C) = leg[1], leg[2]
    return (a, A, angle(sub(C, A)) - angle(sub(c, a)))


def _rigid(im, size, t):
    """rigging.rigid maps p -> dst + rot(p - pivot, angle), like rot()."""
    pivot, dst, ang = t
    return rigid(im, size, pivot, dst, ang)


def connected(im, seed):
    """alpha_connected_fraction from the nearest opaque pixel to the seed."""
    a = np.asarray(im.getchannel('A')) >= 128
    x, y = round(seed[0] + PAD), round(seed[1] + PAD)
    r = 8
    ys, xs = np.nonzero(a[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1])
    if not len(xs):
        return 0.
    k = np.argmin((xs + max(0, x - r) - x) ** 2 + (ys + max(0, y - r) - y) ** 2)
    return alpha_connected_fraction(im, (xs[k] + max(0, x - r) - PAD, ys[k] + max(0, y - r) - PAD))


def render_item(name, view, item, pose, size):
    p = parts(name, view)
    v = view_of(name, view)
    if item.startswith('arm_'):
        side = item[4:]
        src, dst = pose['arms'][side]
        return chain(chain_image(name, view, item), size, src, dst, soft=10)
    if item.startswith('leg_'):
        side = item[4:]
        leg = pose['legs'][side]
        if leg[0] == 'chain':
            return chain(chain_image(name, view, item), size, leg[1], leg[2], soft=12)
        (a, c), (A, C) = leg[1], leg[2]
        a3, A3 = _stretch(a, c, A, C)
        return affine3(chain_image(name, view, item), size, (a, c, a3), (A, C, A3))
    if item.startswith('foot_'):
        f = pose['feet'][item[5:]]
        return _rigid(p[item], size, (f[0], f[1], f[2]))
    if item == 'skirt':
        w, w2, _ = pose['waist']
        return skirt_layer(p['skirt'], size, w, v['ground'], w2, pose['skirt'])
    if item in ('torso', 'pelvis'):
        return _rigid(p[item], size, part_transform(pose, item))
    if item in v.get('accessories', {}):
        return _rigid(p[item], size, part_transform(pose, v['accessories'][item]['parent']))
    raise ValueError(f'{name}/{view}: unknown render item {item}')


@lru_cache(maxsize=96)
def body_layers(name, view, action, phase_i, amount_i, head_i=(0, 0)):
    """Composited layers below and above the head, and the head transform."""
    v = view_of(name, view)
    w, h = v['size']
    size = (w + 2 * PAD, h + 2 * PAD)
    pose = solve_pose(name, view, action, phase_i, amount_i, head_i)
    below = Image.new('RGBA', size)
    above = Image.new('RGBA', size)
    target = below
    for item in v['z_order']:
        if item == 'head':
            target = above
            continue
        target.alpha_composite(render_item(name, view, item, pose, size))
    return below, above, pose


@lru_cache(maxsize=64)
def head_image(name, view, mouth='mouth_rest', eyes=None):
    """Head part with the active mouth and eye sprites, before posing."""
    p = parts(name, view)
    v = view_of(name, view)
    im = p['head'].copy()
    if v['face'] and mouth:
        if v['face']['mouth_cut']:
            a = np.array(im)
            a[np.asarray(p['mouth_cut'].getchannel('A')) > 0] = 0
            im = Image.fromarray(a, 'RGBA')
        im.alpha_composite(p[mouth])
    if v['face'] and eyes:
        im.alpha_composite(p[eyes])
    return im


@lru_cache(maxsize=192)
def pose_image(name, view, action, phase_i, amount_i, head_i=(0, 0), mouth='mouth_rest', eyes=None):
    below, above, pose = body_layers(name, view, action, phase_i, amount_i, head_i)
    out = below.copy()
    neck, neck2, ang = pose['neck']
    out.alpha_composite(_rigid(head_image(name, view, mouth if view != 'back' else None, eyes if view != 'back' else None), out.size, (neck, neck2, ang)))
    out.alpha_composite(above)
    conn = connected(out, neck2)
    if conn < CONNECTED:
        raise ValueError(f'{name}/{view}/{action}: pose breaks the body apart ({conn:.4f} connected)')
    return out


@lru_cache(maxsize=256)
def sprite(name, view, height, facing, action, phase_i, amount_i, head_i=(0, 0), mouth='mouth_rest', eyes=None):
    """Scaled sprite and its ground anchor (x, y) in sprite pixels."""
    v = view_of(name, view)
    im = pose_image(name, view, action, phase_i, amount_i, head_i, mouth, eyes)
    scale = height / v['body_height']
    im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.Resampling.LANCZOS)
    x = round((PAD + v['anchor_x']) * scale)
    y = round((PAD + v['ground']) * scale)
    if view == 'side' and facing == 'left':
        im = ImageOps.mirror(im)
        x = im.width - x
    return im, x, y


# Lip-sync shapes (lipsync.py: opening 0..1, width -1 round .. +1 spread).
FALLBACK = {'mouth_small': 'mouth_open', 'mouth_wide': 'mouth_open', 'mouth_spread': 'mouth_open', 'mouth_round': 'mouth_open'}


def viseme(shape, available):
    """Mouth sprite for a lip-sync shape; None means the resting mouth."""
    if shape is None:
        return 'mouth_rest'
    o, w = shape
    if o < .12:
        name = 'mouth_closed'
    elif w > .45 and o < .6:
        name = 'mouth_spread'
    elif w < -.30:
        name = 'mouth_round'
    elif o >= .70:
        name = 'mouth_wide'
    elif o >= .30:
        name = 'mouth_open'
    else:
        name = 'mouth_small'
    while name not in available:
        name = FALLBACK.get(name, 'mouth_open')
    return name


def eyes_for(rig, view, lid, scared):
    face = rig['views'][view]['face']
    if not face:
        return None
    if scared and 'eyes_scared' in face['eyes'] and lid < 3:
        return 'eyes_scared'
    if lid >= 3 and 'eyes_closed' in face['eyes']:
        return 'eyes_closed'
    if lid >= 1 and 'eyes_half' in face['eyes']:
        return 'eyes_half'
    if lid >= 2 and 'eyes_closed' in face['eyes']:
        return 'eyes_closed'
    return None


def select_view(actor, rig):
    """Explicit view, or automatic view from the walk heading."""
    view = actor.get('character_view', 'side')
    facing = actor.get('facing', 'right')
    if view != 'auto':
        return view, (facing if view == 'side' else 'right')
    state = actor.get('_walk_state')
    if not state or 'heading' not in state:
        raise ValueError('automatic view needs a resolved walk_path')
    dx, dy = state['heading']
    if abs(dx) >= abs(dy) * motion.DEPTH_FACTOR:
        return 'side', ('right' if dx >= 0 else 'left')
    v = 'front' if dy >= 0 else 'back'
    if v not in rig['views']:
        return 'side', ('right' if dx >= 0 else 'left') if dx else facing
    return v, 'right'


def qa_pose(name, view, action, phase_i, amount_i):
    """Attachment, connectivity and planted-foot error for one pose."""
    v = view_of(name, view)
    w, h = v['size']
    size = (w + 2 * PAD, h + 2 * PAD)
    pose = solve_pose(name, view, action, phase_i, amount_i)
    layers = {item: render_item(name, view, item, pose, size) for item in v['z_order'] if item != 'head'}
    neck, neck2, ang = pose['neck']
    layers['head'] = _rigid(parts(name, view)['head'], size, (neck, neck2, ang))
    torso = layers['torso']
    r = max(4, round(v['body_height'] * .018))
    checks = {'neck': joint_overlap(torso, layers['head'], neck2, r)}
    for s, (src, dst) in pose['arms'].items():
        checks[f'shoulder_{s}'] = joint_overlap(torso, layers[f'arm_{s}'], dst[0], r)
    lower = 'pelvis' if 'pelvis' in layers else 'skirt'
    checks['waist'] = joint_overlap(layers[lower], torso, pose['waist'][1], r)
    slip = 0.
    for s, f in pose['feet'].items():
        if 'pelvis' in layers:
            checks[f'hip_{s}'] = joint_overlap(layers['pelvis'], layers[f'leg_{s}'], pose['legs'][s][2][0], r)
            checks[f'ankle_{s}'] = joint_overlap(layers[f'leg_{s}'], layers[f'foot_{s}'], f[1], r)
        if f[4]:
            slip = max(slip, length(sub(f[1], f[3])))
    out = pose_image(name, view, action, phase_i, amount_i)
    return {'joint_overlap': checks, 'min_overlap': min(checks.values()), 'foot_slip_px': slip,
            'connected': connected(out, neck2)}


QA_MIN_OVERLAP = .12     # same joint-cover floor as the V0.4.17 turnaround rigs
QA_MAX_SLIP = 1.


def qa_sweep(name, walk_step=6, other_step=12):
    """Every view x movement over a phase grid. A broken pose (body falling
    apart) raises inside pose_image; weak joints and sliding feet are listed."""
    rig = rig_of(name)
    worst = {'min_overlap': 1., 'worst_joint': None, 'max_foot_slip_px': 0., 'min_connected': 1.}
    problems, count = [], 0
    for view in rig['views']:
        for action in motion.ACTIONS:
            for ph in range(0, PHASES, walk_step if action == 'walk' else other_step):
                q = qa_pose(name, view, action, ph, AMOUNTS)
                count += 1
                joint = min(q['joint_overlap'], key=q['joint_overlap'].get)
                if q['min_overlap'] < worst['min_overlap']:
                    worst.update(min_overlap=q['min_overlap'], worst_joint=f'{view}/{action}/{ph}/{joint}')
                worst['max_foot_slip_px'] = max(worst['max_foot_slip_px'], q['foot_slip_px'])
                worst['min_connected'] = min(worst['min_connected'], q['connected'])
                if q['min_overlap'] < QA_MIN_OVERLAP:
                    problems.append(f'{view} {action} phase {ph}: {joint} is barely attached ({q["min_overlap"]:.2f})')
                if q['foot_slip_px'] > QA_MAX_SLIP:
                    problems.append(f'{view} {action} phase {ph}: planted foot slides {q["foot_slip_px"]:.1f}px')
    return {'poses': count, **{k: (round(float(v), 4) if isinstance(v, float) else v) for k, v in worst.items()},
            'problems': problems}


def clear_caches():
    for f in (parts, chain_image, body_layers, head_image, pose_image, sprite):
        f.cache_clear()


load_approved()
