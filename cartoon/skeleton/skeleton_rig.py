"""V0.5.0 runtime for auto-rigged standardized characters (renderer skeleton_rig).

One engine draws every character made by auto_rig.py: limb chains are skinned
across the elbow/knee with the measured-rig mesh code (rigging.chain), the
torso/head/feet are rigid parts about their inferred pivots, and the face uses
the character's own mouth and eye sprites. Approved rigs are loaded from
assets/rig_characters/*/rig.json; every part is hash-pinned.
"""
from cartoon.paths import PROJECT_ROOT
from functools import lru_cache
from pathlib import Path
import json, math
import numpy as np
from PIL import Image, ImageFilter, ImageOps

from cartoon.rigs.rigging import PAD, add, sub, rot, length, angle, chain, rigid, solve, ik, alpha_connected_fraction, joint_overlap
from cartoon.skeleton import standard_character as sc
from cartoon.skeleton import skeleton_motion as motion

ASSETS = PROJECT_ROOT / 'assets'
RIGS = {}            # id -> (rig, folder)
PHASES, AMOUNTS = 48, 16
TILT_STEPS, NOD_STEPS = 5, 4
CONNECTED = .985


_sha = sc.file_sha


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
    return {k: v[0] for k, v in RIGS.items() if v[0].get('status') == 'approved' and k not in LOOKS}


LOOKS = {}           # V0.6.1a: look id -> (base id, look)
LOOK_HEAD_PAD = .14  # room around a look's head for a cap or turban (body heights)


def install_look(name, base, look):
    """A new character from a standard base by changing clothes (looks.py).
    It shares the base's reviewed rig, so every movement, posture, prop and
    face of the base works unchanged; only the part images are recoloured."""
    from cartoon.skeleton import looks
    if base not in RIGS or base in LOOKS:
        raise ValueError(f'{name}: base {base} is not an installed standard character')
    rig, folder = RIGS[base]
    looks.validate_look(look, looks.read_wardrobe(str(folder)))
    RIGS[name] = ({**rig, 'id': name, 'look_of': base}, folder)
    LOOKS[name] = (base, json.loads(json.dumps(look)))
    clear_caches()


def supports_grounded_walk(name):
    """A grounded walker needs articulated legs and both pivot views."""
    if name not in RIGS:
        return False
    rig = rig_of(name)
    actions = rig['capabilities']['action_views']
    return (rig['body_type'] == 'legs'
            and 'side' in actions.get('walk', ())
            and 'side' in actions.get('run', ())
            and {'side', 'front'}.issubset(actions.get('idle', ())))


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
    if name in LOOKS:
        from cartoon.skeleton import looks
        base, look = LOOKS[name]
        return looks.recolor_parts(parts(base, view), look, looks.read_wardrobe(str(RIGS[base][1])),
                                   view_of(base, view)['body_height'])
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


def _smooth(x):
    x = max(0., min(1., x))
    return x * x * (3 - 2 * x)


def _lerp2(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def _raster(im, size, xs, ys, grid):
    """Draw a deformed regular mesh: each source triangle is mapped back from
    its destination triangle (rigging.chain's sampling, any grid mapping)."""
    minx = max(0, math.floor(min(p[0] for p in grid.values())) - 2); maxx = min(size[0], math.ceil(max(p[0] for p in grid.values())) + 2)
    miny = max(0, math.floor(min(p[1] for p in grid.values())) - 2); maxy = min(size[1], math.ceil(max(p[1] for p in grid.values())) + 2)
    w, h = maxx - minx, maxy - miny
    if w <= 0 or h <= 0:
        return Image.new('RGBA', size)
    mx = np.full((h, w), -1., dtype=np.float32); my = mx.copy()
    for y, Y in zip(ys, ys[1:]):
        for x, X in zip(xs, xs[1:]):
            for src in (((x, y), (X, y), (X, Y)), ((x, y), (X, Y), (x, Y))):
                p, q, r = [sub(grid[i], (minx, miny)) for i in src]
                v = sub(q, p); z = sub(r, p); det = v[0] * z[1] - v[1] * z[0]
                if abs(det) < .001:
                    continue
                l = max(0, math.floor(min(p[0], q[0], r[0]))); rr = min(w, math.ceil(max(p[0], q[0], r[0])) + 1)
                t = max(0, math.floor(min(p[1], q[1], r[1]))); bb = min(h, math.ceil(max(p[1], q[1], r[1])) + 1)
                if l >= rr or t >= bb:
                    continue
                gy, gx = np.ogrid[t:bb, l:rr]; xx = gx - p[0]; yy = gy - p[1]
                u = (xx * z[1] - yy * z[0]) / det; k = (v[0] * yy - v[1] * xx) / det
                ok = (u >= -1e-5) & (k >= -1e-5) & (u + k <= 1.00001)
                s, ss, sss = src
                mx[t:bb, l:rr][ok] = (s[0] + u * (ss[0] - s[0]) + k * (sss[0] - s[0]))[ok]
                my[t:bb, l:rr][ok] = (s[1] + u * (ss[1] - s[1]) + k * (sss[1] - s[1]))[ok]
    ar = np.asarray(im, dtype=np.float32) / 255
    ar[:, :, :3] *= ar[:, :, 3:4]
    valid = (mx >= 0) & (my >= 0) & (mx < im.width) & (my < im.height)
    x = np.clip(mx, 0, im.width - 1); y = np.clip(my, 0, im.height - 1)
    X = x.astype(int); Y = y.astype(int); xf = (x - X)[..., None]; yf = (y - Y)[..., None]
    X1 = np.minimum(X + 1, im.width - 1); Y1 = np.minimum(Y + 1, im.height - 1)
    pixels = (ar[Y, X] * (1 - xf) + ar[Y, X1] * xf) * (1 - yf) + (ar[Y1, X] * (1 - xf) + ar[Y1, X1] * xf) * yf
    pixels[~valid] = 0
    pixels[:, :, :3] /= np.maximum(pixels[:, :, 3:4], 1e-6)
    out = Image.new('RGBA', size)
    out.alpha_composite(Image.fromarray(np.uint8(np.clip(pixels * 255, 0, 255)), 'RGBA'), (minx, miny))
    return out


def skin(im, size, src, dst, soft=12, step=8, widths=None):
    """V0.5.1 forward skinning along a joint chain src[0..n] -> dst[0..n].
    Each segment moves rigidly, with a stretch along its bone when the
    destination bone is shorter (a thigh foreshortened toward the camera);
    neighbouring segments blend over +-soft px around each inner joint. Used
    for a long garment bending at the hip and knee and for front-view seated
    legs. Points before the first joint follow the first segment, points past
    the last joint (a hem, a foot) follow the last one unstretched. widths:
    optional per-segment thickness scale across the bone (a garment lap).
    soft: one blend width, or one per inner joint (a wide garment needs a
    wide blend at a sharp bend, or its mesh folds over and opens a hole)."""
    n = len(src) - 1
    softs = tuple(soft) if isinstance(soft, (tuple, list)) else (soft,) * max(1, n - 1)
    widths = widths or (1.,) * n
    segs = []
    for i in range(n):
        a, b, A, B = src[i], src[i + 1], dst[i], dst[i + 1]
        L = max(1e-6, length(sub(b, a)))
        segs.append((a, A, sub(b, a), sub(B, A), L, length(sub(B, A)) / L, widths[i]))
    axes = []
    for j in range(1, n):
        u0, u1 = segs[j - 1][2], segs[j][2]
        ax = add((u0[0] / segs[j - 1][4], u0[1] / segs[j - 1][4]), (u1[0] / segs[j][4], u1[1] / segs[j][4]))
        n_ = length(ax)
        axes.append((ax[0] / n_, ax[1] / n_) if n_ > .1 else (u1[0] / segs[j][4], u1[1] / segs[j][4]))

    def seg_map(i, p):
        a, A, b, B, L, k, wk = segs[i]
        u = (b[0] / L, b[1] / L)
        LB = max(1e-6, length(B)); U = (B[0] / LB, B[1] / LB)
        q = sub(p, a)
        al = q[0] * u[0] + q[1] * u[1]; pe = (-q[0] * u[1] + q[1] * u[0]) * wk
        if i == n - 1 and al > L:
            al2 = L * k + (al - L)
        elif i == 0 and al < 0:
            al2 = al
        else:
            al2 = al * k
        return add(A, (al2 * U[0] - pe * U[1], al2 * U[1] + pe * U[0]))

    x0, y0, x1, y1 = im.getbbox()
    xs = list(range(x0, x1, step)) + [x1]; ys = list(range(y0, y1, step)) + [y1]
    grid = {}
    for y in ys:
        for x in xs:
            f = seg_map(0, (x, y))
            for j in range(1, n):
                ax = axes[j - 1]; q = sub((x, y), src[j]); sf = softs[j - 1]
                w = _smooth((q[0] * ax[0] + q[1] * ax[1] + sf) / (2 * sf))
                if w > 0:
                    f = _lerp2(f, seg_map(j, (x, y)), w)
            grid[x, y] = add(f, (PAD, PAD))
    return _raster(im, size, xs, ys, grid)


def quant_head(head):
    return (round(max(-1., min(1., head[0])) * TILT_STEPS), round(max(0., min(1., head[1])) * NOD_STEPS))


SETTLE_STEPS = 32        # posture (sit down / lie down) quantization
SLEEP_MARGIN = 1.        # lying bodies are long: extra canvas each side (body heights)


def margin(v, posture):
    """(x shift, canvas size) of the drawing canvas. A sleeping body lies
    across the canvas, so its canvas is wider and every point moves right
    by the shift; the sprite anchor moves with it."""
    w, h = v['size']
    ox = round(SLEEP_MARGIN * v['body_height']) if posture and posture[0] == 'sleep' else 0
    return ox, (w + 2 * PAD + 2 * ox, h + 2 * PAD)
ARM_BEND = {'near': 1., 'far': 1., 'left': 1., 'right': -1.}   # elbows down and outward
LIE_DEPTH = .065         # half the body depth (body heights): lying back rests on the bed
HIP_BELOW_WAIST = .05    # long garment virtual hip (body heights below the waist)
DRAPE_CLEAR = .02         # seated drape: hem's back edge this far in front of the hip (body heights)
GARMENT_LAP = .70        # seated long garment: lap thickness relative to the hanging garment
GARMENT_HIP_SOFT = .11   # seated long garment: blend width at the hip bend (body heights)
HIP_BEND_SOFT = .05      # V0.5.2b reach poses: thigh-from-pelvis blend width at the hip (body heights)
GARMENT_DRAPE = 1.6      # a garment may fall this much longer than the shin to reach the floor


def leg_joints(v, J, body_type, side):
    """Hip, knee, ankle of one leg; a long garment gets virtual joints from
    its waist and ankle, so the garment can bend where the legs would."""
    if body_type == 'legs':
        return J[f'hip_{side}'], J[f'knee_{side}'], J[f'ankle_{side}']
    w, ankle = J['waist'], J[f'ankle_{side}']
    hip = (w[0] + (ankle[0] - w[0]) * .6 if side in ('left', 'right') else w[0], w[1] + HIP_BELOW_WAIST * v['body_height'])
    return hip, _lerp2(hip, ankle, .5), ankle


def hold_items(hold):
    """(prop id, hand, size factor) per held prop. V0.5.2b: a prop handed
    between characters of different heights keeps one size, so its entry
    carries a third value (the first holder's height over this one's)."""
    return [(h[0], h[1], h[2] if len(h) > 2 else 1.) for h in hold]


def solve_pose(name, view, action, phase_i, amount_i, head_i=(0, 0), posture=('stand', 0), seat=None, hold=(), reach=None):
    """Posed joint positions and per-item transforms (source pixels).
    posture: (kind, settle step of SETTLE_STEPS); seat: (seat height, lie dx,
    lie dy, lie angle) in source pixels/radians from the seat prop.
    hold: V0.5.2 held props ((prop id, hand lead/other/both[, size]), ...).
    reach: V0.5.2b (hand, grip, x, y[, crouch]) for pick and give: the grip
    point of the prop being taken or handed over goes to (x, y); a pick may
    crouch (body heights) to reach low."""
    rig = rig_of(name)
    v = view_of(name, view)
    J = {k: tuple(p) for k, p in v['joints'].items()}
    body_type = rig['body_type']
    head = (head_i[0] / TILT_STEPS, head_i[1] / NOD_STEPS)
    grips = tuple((hand, grip_of(pid)['grip']) for pid, hand, _ in hold_items(hold))
    pivot = action == 'pivot'
    if pivot:
        action = 'idle'
    grounded = action == 'grounded_walk'
    if grounded:
        action = 'walk'
    m = motion.pose(view, body_type, action, phase_i / PHASES, amount_i / AMOUNTS, v, head,
                    (posture[0], posture[1] / SETTLE_STEPS), grips,
                    (reach[0], (reach[2], reach[3])) + tuple(reach[4:]) if reach else None)
    if grounded:
        motion.grounded_step(m, phase_i / PHASES, amount_i / AMOUNTS, v['body_height'])
    if pivot:
        motion.pivot_step(m, view, phase_i / PHASES, v['body_height'])
    use = use_contact(name, view, action, m, hold)
    take = reach[1] if reach else None      # grip of the prop being taken or handed over
    sides = sc.SIDES[view]
    if m['sit'] > 0:
        if seat is None:
            raise ValueError(f'{name}: sitting or sleeping needs a seat')
        pose = _seated(name, v, J, body_type, view, m, seat, margin(v, posture)[0])
        pose['use'] = use
        pose['take'] = take
        _reach(pose, v, J, m)
        pose['prop_tilt'] = m.get('prop_tilt', 0.)
        return pose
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
        crouch = .9 if action == 'walk' else 3.0 if action == 'run' else 0.
        R = (R[0], R[1] + drop + (crouch * a * v['body_height'] / motion.REFERENCE_HEIGHT if crouch else 0.))
        for s in sides:
            bones = (J[f'hip_{s}'], J[f'knee_{s}'], J[f'ankle_{s}'])
            legs[s] = ('chain', bones, solve(bones, add(bones[0], R), targets[s], -1))
            if take is not None:
                # V0.5.2b: reaching low swings the thigh far forward; its top
                # bends out of the (upright) pelvis instead of pulling off it.
                legs[s] += ((J['waist'], add(J['waist'], R)),)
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
    T, spine = trunk(J, waist2, 0., ta, v['body_height'])
    neck2 = add(T(J['neck']), (0., m['head_dy']))
    arms = {}
    for s in sides:
        S, E, W = J[f'shoulder_{s}'], J[f'elbow_{s}'], J[f'wrist_{s}']
        du, dl = m['arms'][s]
        S2 = T(S)
        tuck = m.get('tuck', {}).get(s, 0.)
        if tuck:
            # A raised front arm slides its shoulder toward the body midline so
            # the sleeve keeps covering the armpit edge of the torso art.
            S2 = add(S2, (math.copysign(tuck * v['body_height'], J['waist'][0] - S[0]), 0.))
        E2 = add(S2, rot(sub(E, S), ta + du))
        W2 = add(E2, rot(sub(W, E), ta + du + dl))
        arms[s] = ((S, E, W), (S2, E2, W2))
    pose = {'root': R, 'waist': (waist, waist2, ta), 'neck': (J['neck'], neck2, ta + m['head']),
            'arms': arms, 'legs': legs, 'feet': feet, 'skirt': m['skirt'], 'torso_point': T,
            'name': name, 'view': view, 'use': use, 'take': take}
    if spine:
        pose['spine'] = spine
    _reach(pose, v, J, m)
    pose['prop_tilt'] = m.get('prop_tilt', 0.)
    return pose


SEATED_THIGH_SLOPE = .35   # a thigh may slope this far down (rad) to set the foot on the floor
SPINE = .45      # share of a forward lean bent below the chest


def trunk(J, waist2, pa, lean, H):
    """Upper-body transform. Upright (lean 0) the torso turns rigidly with the
    pelvis exactly as in V0.5.0. A lean bends the spine: the torso's lower
    edge stays on the pelvis (no gap at the back of the waist), the chest
    takes part of the lean and the shoulders, neck and head all of it."""
    waist = J['waist']
    if lean == 0:
        return (lambda p: add(waist2, rot(sub(p, waist), pa))), None
    chest = _lerp2(waist, J['neck'], .5)
    chest2 = add(waist2, rot(sub(chest, waist), pa + SPINE * lean))
    low = (waist[0], waist[1] + .04 * H)
    T = lambda p: add(chest2, rot(sub(p, chest), pa + lean))
    return T, ((low, waist, chest, J['neck']), (add(waist2, rot(sub(low, waist), pa)), waist2, chest2, T(J['neck'])))


def anchor_point(pose, v, J, anchor, side):
    """Posed body point an IK hand target is measured from."""
    if anchor == 'ground':
        return (v['anchor_x'], v['ground'])
    if anchor in ('shoulder', 'reach'):
        return pose['arms'][side][1][0]
    if anchor == 'mouth':
        neck, neck2, ang = pose['neck']
        face = v.get('face')
        if face and face.get('mouth_region'):
            r = face['mouth_region']
            c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
        else:
            c = (neck[0] + .05 * v['body_height'], neck[1] - .06 * v['body_height'])
        return add(neck2, rot(sub(c, neck), ang))
    if anchor == 'ear':
        neck, neck2, ang = pose['neck']
        return add(neck2, rot(sub(ear_point(pose['name'], pose['view']), neck), ang))
    T = pose['torso_point']
    if anchor == 'chest':
        c = _lerp2(J['neck'], J['waist'], .4)
        return T((chest_front(pose['name'], pose['view']), c[1]) if pose['view'] == 'side' else c)
    if anchor == 'waist':
        return T(J['waist'])
    raise ValueError(f'unknown hand anchor {anchor!r}')


def _reach(pose, v, J, m):
    """Blend arms toward IK hand targets (namaste, eat, pick). Bone lengths
    are kept; elbows bend down and outward. Records each target for QA and
    the posed wrist and forearm direction as a hand socket for props."""
    H = v['body_height']
    ta = pose['waist'][2]
    pose['reach'] = {}
    use = pose.get('use')
    aims = m.get('aim', {})
    for s, (spec, w) in m['targets'].items():
        (S, E, W), (S2, E2, W2) = pose['arms'][s]
        unit = {'reach': length(sub(E, S)) + length(sub(W, E))}   # 'reach': offsets in arm lengths
        held = use is not None and s == use[2]
        point = any(anchor == 'point' for anchor, _, _ in spec)
        hand = angle(sub(W2, E2))
        # A prop action puts the prop's contact point (glass rim, phone
        # speaker) on the body, not the wrist. The wrist-to-contact offset
        # turns with the hand, so the arm is solved again a few times.
        # V0.5.2b: taking or handing over, the prop's grip point (the palm,
        # a plate just above it) goes to the 'point' anchor the same way.
        for _ in range(4 if held or point else 1):
            target = (0., 0.)
            for anchor, (dx, dy), share in spec:
                if held and anchor == use[0]:
                    p = sub(anchor_point(pose, v, J, anchor, s), use[1](hand))
                    target = add(target, (p[0] * share, p[1] * share))
                    continue
                if anchor == 'point':
                    p = sub((dx, dy), take_offset(pose, v, s, hand))
                    target = add(target, (p[0] * share, p[1] * share))
                    continue
                p = anchor_point(pose, v, J, anchor, s)
                u = unit.get(anchor, H)
                off = (dx * u, dy * u) if anchor == 'ground' else rot((dx * u, dy * u), ta)
                target = add(target, ((p[0] + off[0]) * share, (p[1] + off[1]) * share))
            if w <= 0:
                break
            l1, l2 = length(sub(E, S)), length(sub(W, E))
            mid, end = ik(S2, target, l1, l2, ARM_BEND[s])
            E3 = _lerp2(E2, mid, w)
            E3 = add(S2, rot((l1, 0.), angle(sub(E3, S2))))
            W3 = _lerp2(W2, end, w)
            W3 = add(E3, rot((l2, 0.), angle(sub(W3, E3))))
            fore = angle(sub(W3, E3))
            hand = fore
            if s in aims:
                hand = fore + ((aims[s][0] - fore + math.pi) % math.tau - math.pi) * aims[s][1]
        pose['reach'][s] = target
        if w > 0:
            pose['arms'][s] = ((S, E, W), (S2, E3, W3))
    pose['wrist_turn'] = {}
    for s, (aim, w) in m.get('aim', {}).items():
        (S, E, W), (S2, E2, W2) = pose['arms'][s]
        turn = (aim - angle(sub(W2, E2)) + math.pi) % math.tau - math.pi
        if abs(turn * w) > 1e-6:
            pose['wrist_turn'][s] = turn * w
    pose['hands'] = {s: (dst[2], angle(sub(dst[2], dst[1])) + pose['wrist_turn'].get(s, 0.))
                     for s, (src, dst) in pose['arms'].items()}


def _seated(name, v, J, body_type, view, m, seat, ox=0.):
    """Sit on a seat (and lie down on a bed) from the standing rest pose, in
    the side view. s: 0 standing .. 1 seated; l: 0 seated on the bed edge ..
    1 lying. The hip lands on the seat above the sprite anchor; feet stay on
    the ground when the shin reaches it, otherwise they hang (a child on a
    chair); a long garment drapes to the floor. ox: canvas shift (margin)."""
    if view != 'side':
        raise ValueError(f'{name}: sitting and sleeping are drawn in the side view only')
    H = v['body_height']
    s, l = m['sit'], m['lie']
    es, el = _smooth(s), _smooth(l)
    seat_h, lie_dx, lie_dy, lie_angle = seat
    sides = sc.SIDES[view]
    ground = v['ground']
    theta = -math.pi / 2 + lie_angle          # lying body direction
    legsrc = {side: leg_joints(v, J, body_type, side) for side in sides}
    rest_hip = legsrc[sides[0]][0]
    # The thigh's (or garment's) back edge rests on the seat.
    hip_seat = (v['anchor_x'] + ox, ground - seat_h - seat_clearance(name, view))
    # Sit down: hips travel back and down, the trunk leans forward and returns.
    hip = _lerp2(rest_hip, hip_seat, es)
    hip = (hip[0] - .05 * H * math.sin(math.pi * es), hip[1])
    lean = .38 * math.sin(math.pi * es)
    pa = 0.
    if l > 0:
        # Lie down: the pelvis turns back about the hip until the body lies
        # along the bed; the body centre lands on the bed's sleeping line.
        centre = (v['anchor_x'], ground - H / 2)
        lie_c = (v['anchor_x'] + ox + lie_dx, ground + lie_dy)
        hip_lie = sub(add(lie_c, rot((0., -LIE_DEPTH * H), lie_angle)), rot(sub(centre, rest_hip), theta))
        hip = _lerp2(hip_seat, hip_lie, el)
        pa = theta * el
        lean = 0.
    waist = J['waist']
    waist2 = add(hip, rot(sub(waist, rest_hip), pa))
    ta = pa + lean + m['torso']
    T, spine = trunk(J, waist2, pa, lean + m['torso'], H)
    legs, feet, chains = {}, {}, {}
    for side in sides:
        h0, k0, a0 = bones = legsrc[side]
        l1, l2 = length(sub(k0, h0)), length(sub(a0, k0))
        h2 = add(hip, rot(sub(h0, rest_hip), pa))
        depth = -.022 * H if side == 'far' else 0.
        foot_y = a0[1]                         # ankle height when the foot is on the ground
        knee_s = add(hip_seat, rot((l1, 0.), .05))
        drop = foot_y - knee_s[1]
        if body_type != 'legs' and drop < l2 * GARMENT_DRAPE:
            ankle_s = (knee_s[0] + .12 * l2, foot_y)      # the drape reaches the floor
        elif drop >= l2 * .995 + l1 * math.sin(SEATED_THIGH_SLOPE):
            ankle_s = add(knee_s, rot((0., l2), .12))     # feet hang
        else:
            ankle_s = (hip_seat[0] + l1 + .15 * l2, foot_y)
        hanging = ankle_s[1] < foot_y - .5
        ankle_s = (ankle_s[0] + depth, ankle_s[1] + depth * .3)
        # Seated leg: bones keep their lengths; cloth stretches to the floor.
        seated = solve(bones, hip_seat, ankle_s, -1) if body_type == 'legs' else (hip_seat, knee_s, ankle_s)
        if l > 0:
            # Lying: thigh along the body, knee slightly raised.
            knee_l = add(h2, rot((0., l1), theta))
            ankle_l = add(knee_l, rot((0., l2), theta + .14))
            s1 = length(sub(seated[1], seated[0])) * (1 - el) + l1 * el
            s2 = length(sub(seated[2], seated[1])) * (1 - el) + l2 * el
            knee2 = _lerp2(add(h2, sub(seated[1], hip_seat)), knee_l, el)
            knee2 = add(h2, rot((s1, 0.), angle(sub(knee2, h2))))
            ankle2 = _lerp2(add(h2, sub(seated[2], hip_seat)), ankle_l, el)
            dst = (h2, knee2, add(knee2, rot((s2, 0.), angle(sub(ankle2, knee2)))))
        elif body_type == 'legs':
            dst = solve(bones, h2, _lerp2(a0, ankle_s, es), -1)
        else:
            dst = (h2, _lerp2(add(k0, sub(h2, h0)), knee_s, es), _lerp2(a0, ankle_s, es))
        # Planted feet stay flat; hanging or lying feet follow the shin.
        shin_turn = angle(sub(dst[2], dst[1])) - angle(sub(a0, k0))
        foot_angle = shin_turn * (el if l > 0 else es if hanging else 0.)
        if body_type == 'legs':
            legs[side] = ('chain', bones, dst)
        feet[side] = (a0, dst[2], foot_angle, dst[2], True)
        chains[side] = (bones, dst)
    neck2 = add(T(J['neck']), (0., m['head_dy']))
    arms = {}
    for side in sides:
        S, E, W = J[f'shoulder_{side}'], J[f'elbow_{side}'], J[f'wrist_{side}']
        du, dl = m['arms'][side]
        S2 = T(S)
        E2 = add(S2, rot(sub(E, S), ta + du))
        arms[side] = ((S, E, W), (S2, E2, add(E2, rot(sub(W, E), ta + du + dl))))
    pose = {'root': sub(hip, rest_hip), 'waist': (waist, waist2, ta), 'pelvis': pa,
            'neck': (J['neck'], neck2, ta + m['head']), 'arms': arms, 'legs': legs, 'feet': feet,
            'skirt': 0., 'torso_point': T, 'seated': (s, l), 'name': name, 'view': view}
    if spine:
        pose['spine'] = spine
    if body_type == 'long_garment':
        # The garment bends with the virtual leg: waist, hip, knee, hem.
        (h0, k0, a0), (h2, k2, a2) = chains[sides[0]]
        pose['skirt_chain'] = ((waist, h0, k0, a0), (waist2, h2, k2, a2))
        # The lap thins as she sits; a hem wider than the lap is gathered so
        # the drape hangs in front of the seat instead of under the hip.
        back = hem_back(name, view)
        room = a2[0] - h2[0] - DRAPE_CLEAR * H
        drape = min(1., max(.4, room / back)) if back > 0 else 1.
        pose['skirt_widths'] = (1., 1. + (GARMENT_LAP - 1.) * es, 1. + (drape - 1.) * es * (1. - el))
    return pose


@lru_cache(maxsize=16)
def ear_point(name, view):
    """Side view: the ear, taken as the middle of the head art (source px)."""
    box = parts(name, view)['head'].getchannel('A').getbbox()
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


@lru_cache(maxsize=16)
def hem_back(name, view):
    """Side view: how far a long garment reaches behind its knee-ankle line
    between knee and hem (source px), the widest row."""
    v = view_of(name, view)
    h0, k0, a0 = leg_joints(v, v['joints'], 'long_garment', sc.SIDES[view][0])
    a = np.asarray(parts(name, view)['skirt'].getchannel('A')) >= 128
    best = 0.
    for y in range(max(0, round(k0[1])), a.shape[0]):
        xs = np.nonzero(a[y])[0]
        if len(xs):
            line = k0[0] + (a0[0] - k0[0]) * (y - k0[1]) / max(1e-6, a0[1] - k0[1])
            best = max(best, line - float(xs.min()))
    return best


@lru_cache(maxsize=16)
def chest_front(name, view):
    """Side view: x of the torso's front edge at chest height (hands meet
    in front of the body, not inside it)."""
    v = view_of(name, view)
    c = _lerp2(tuple(v['joints']['neck']), tuple(v['joints']['waist']), .4)
    a = np.asarray(parts(name, view)['torso'].getchannel('A')) >= 128
    xs = np.nonzero(a[min(a.shape[0] - 1, round(c[1]))])[0]
    return float(xs.max()) if len(xs) else c[0]


@lru_cache(maxsize=32)
def hand_length(name, view, side):
    """Wrist to fingertip along the forearm direction, from the hand art."""
    v = view_of(name, view)
    E, W = tuple(v['joints'][f'elbow_{side}']), tuple(v['joints'][f'wrist_{side}'])
    u = rot((1., 0.), angle(sub(W, E)))
    a = np.asarray(parts(name, view)[f'hand_{side}'].getchannel('A')) >= 128
    ys, xs = np.nonzero(a)
    if not len(xs):
        return .04 * v['body_height']
    return float(max(1., np.max((xs - W[0]) * u[0] + (ys - W[1]) * u[1])))


@lru_cache(maxsize=16)
def seat_clearance(name, view):
    """How far below the hip the thigh (or garment) reaches once it turns
    forward: its back edge at the hip row, so the seated hip sits that much
    above the seat instead of sinking the lap into it."""
    rig = rig_of(name)
    v = view_of(name, view)
    J = {k: tuple(p) for k, p in v['joints'].items()}
    side = sc.SIDES[view][0]
    hip = leg_joints(v, J, rig['body_type'], side)[0]
    im = chain_image(name, view, f'leg_{side}') if rig['body_type'] == 'legs' else parts(name, view)['skirt']
    a = np.asarray(im.getchannel('A')) >= 128
    row = min(a.shape[0] - 1, round(hip[1] + .02 * v['body_height']))
    xs = np.nonzero(a[row])[0]
    if not len(xs):
        return 0.
    lap = 1. if rig['body_type'] == 'legs' else GARMENT_LAP
    return float(max(0., hip[0] - xs.min()) * .85 * lap)


def max_grounded_seat(name, view='side'):
    """The highest seat, as a fraction of the character's height, on which
    the seated feet (or a long garment's hem) still reach the ground. It uses
    the same test as _seated; a higher seat leaves the feet hanging."""
    rig = rig_of(name)
    if view not in rig['views']:
        return None
    v = view_of(name, view)
    J = {k: tuple(p) for k, p in v['joints'].items()}
    clear = seat_clearance(name, view)
    out = []
    for side in sc.SIDES[view]:
        h0, k0, a0 = leg_joints(v, J, rig['body_type'], side)
        l1, l2 = length(sub(k0, h0)), length(sub(a0, k0))
        reach = l2 * .995 + l1 * math.sin(SEATED_THIGH_SLOPE)
        if rig['body_type'] != 'legs':
            reach = max(reach, l2 * GARMENT_DRAPE)
        # knee_s = hip_seat + l1 * sin(.05) below it; the drop to the ankle must stay under reach.
        out.append(reach + v['ground'] - a0[1] - clear + l1 * math.sin(.05))
    return max(0., min(out)) / v['body_height']


def part_transform(pose, part):
    """(pivot, dst, angle) rigid equivalent for attaching an accessory."""
    if part == 'head':
        return pose['neck']
    if part == 'torso' and 'spine' in pose:
        src, dst = pose['spine']
        return (src[2], dst[2], pose['waist'][2])
    if part in ('torso', 'pelvis', 'skirt'):
        w, w2, ta = pose['waist']
        return (w, w2, ta if part == 'torso' else pose.get('pelvis', 0.))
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


KNEE_FILL = 1.           # V0.5.2b reach poses: share of thigh and shin (from the knee) drawn rigidly underneath


def _knee_fill(im, size, bones, dst):
    """Rigid thigh and shin pieces, drawn under a sharply bent leg: on the
    inner side of the bend they overlap and close the wedge the skinned mesh
    leaves between a wide garment's thigh and the calf (a deep crouch presses
    calf against thigh). Nothing above the hip turns with the thigh."""
    h, k, a = bones
    H2, K2, A2 = dst
    ut, us = sub(k, h), sub(a, k)
    lt, ls = length(ut), length(us)
    ax = add((ut[0] / lt, ut[1] / lt), (us[0] / ls, us[1] / ls))
    n = length(ax)
    alpha = np.asarray(im.getchannel('A'))
    ys, xs = np.mgrid[0:alpha.shape[0], 0:alpha.shape[1]]
    d = ((xs - k[0]) * ax[0] + (ys - k[1]) * ax[1]) / n
    out = Image.new('RGBA', size)
    for keep, pivot, P, turn in (((d >= 0) & (d <= KNEE_FILL * ls), k, K2, angle(sub(A2, K2)) - angle(us)),
                                 ((d < 0) & (d >= -KNEE_FILL * lt), h, H2, angle(sub(K2, H2)) - angle(ut))):
        piece = im.copy()
        piece.putalpha(Image.fromarray(np.where(keep, alpha, 0).astype(np.uint8)))
        out.alpha_composite(rigid(piece, size, pivot, P, turn))
    return out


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
        turn = pose.get('wrist_turn', {}).get(side)
        if turn:
            # Hand bends at the wrist (namaste palms up, a plate held level).
            S, E, W = src
            tip = add(W, rot((hand_length(name, view, side), 0.), angle(sub(W, E))))
            fore = angle(sub(dst[2], dst[1])) - angle(sub(W, E))
            tip2 = add(dst[2], rot(sub(tip, W), fore + turn))
            return skin(chain_image(name, view, item), size, (S, E, W, tip), dst + (tip2,), soft=10)
        return chain(chain_image(name, view, item), size, src, dst, soft=10)
    if item.startswith('leg_'):
        side = item[4:]
        leg = pose['legs'][side]
        if leg[0] == 'chain' and len(leg) > 3:
            (w, W2) = leg[3]
            im = chain_image(name, view, item)
            out = _knee_fill(im, size, leg[1], leg[2])
            out.alpha_composite(skin(im, size, (w,) + leg[1], (W2,) + leg[2],
                                     soft=(HIP_BEND_SOFT * v['body_height'], 12)))
            return out
        if leg[0] == 'chain':
            return chain(chain_image(name, view, item), size, leg[1], leg[2], soft=12)
        (a, c), (A, C) = leg[1], leg[2]
        a3, A3 = _stretch(a, c, A, C)
        return affine3(chain_image(name, view, item), size, (a, c, a3), (A, C, A3))
    if item.startswith('foot_'):
        f = pose['feet'][item[5:]]
        return _rigid(p[item], size, (f[0], f[1], f[2]))
    if item == 'skirt':
        if 'skirt_chain' in pose:
            src, dst = pose['skirt_chain']
            return skin(p['skirt'], size, src, dst, soft=(GARMENT_HIP_SOFT * v['body_height'], 14),
                        widths=pose['skirt_widths'])
        w, w2, _ = pose['waist']
        return skirt_layer(p['skirt'], size, w, v['ground'], w2, pose['skirt'])
    if item == 'torso' and 'spine' in pose:
        return skin(p['torso'], size, *pose['spine'], soft=16)
    if item in ('torso', 'pelvis'):
        return _rigid(p[item], size, part_transform(pose, item))
    if item in v.get('accessories', {}):
        return _rigid(p[item], size, part_transform(pose, v['accessories'][item]['parent']))
    raise ValueError(f'{name}/{view}: unknown render item {item}')


@lru_cache(maxsize=96)
def body_layers(name, view, action, phase_i, amount_i, head_i=(0, 0), posture=('stand', 0), seat=None, hold=(), reach=None):
    """Composited layers below and above the head, the pose, and (holding
    props) the same layers without the props for the body checks."""
    v = view_of(name, view)
    size = margin(v, posture)[1]
    pose = solve_pose(name, view, action, phase_i, amount_i, head_i, posture, seat, hold, reach)
    props = [held_prop(name, view, pose, pid, hand, size, k) for pid, hand, k in hold_items(hold)]
    below = Image.new('RGBA', size)
    above = Image.new('RGBA', size)
    body = (Image.new('RGBA', size), Image.new('RGBA', size)) if props else None
    target, k = below, 0
    layers = {}
    for item in v['z_order']:
        if item == 'head':
            target, k = above, 1
            continue
        for pr in props:
            if pr['slot'] == (item, 'before'):
                target.alpha_composite(pr['image'])
        layers[item] = render_item(name, view, item, pose, size)
        target.alpha_composite(layers[item])
        if body:
            body[k].alpha_composite(layers[item])
        for pr in props:
            if pr['slot'] == (item, 'after'):
                target.alpha_composite(pr['image'])
                for side in pr['fingers']:
                    target.alpha_composite(fingers(layers[f'arm_{side}'], pose, side, pr['image'], name, view))
    return below, above, pose, body


# V0.5.2 held props ----------------------------------------------------------
PALM = .45          # palm centre along the hand, share of the hand length
PLATE_LIFT = .02    # a plate rests on the palm, body heights above its centre


def grip_of(prop_id):
    from cartoon.skeleton import prop_grip
    r = prop_grip.approved(prop_id)
    if r is None:
        raise ValueError(f'{prop_id}: no approved grip (tools/grip_prop.py)')
    return r


def use_contact(name, view, action, m, hold):
    """(body anchor, wrist-to-contact offset by hand angle, side) for a prop action done
    with a held prop, or None: drink puts the glass rim at the lips, phone the
    speaker at the ear, whatever the prop's size and grip point."""
    from cartoon.skeleton import prop_grip
    need = prop_grip.ACTION_USE.get(action)
    if not m.get('use') or not need:
        return None
    side, anchor, aim, tilt = m['use']
    for pid, hand, k in hold_items(hold):
        r = grip_of(pid)
        if hand == 'lead' and need in r.get('uses', []):
            im, g = prop_grip.scaled(pid, view_of(name, view)['body_height'] * k)
            c = prop_grip.USE_CONTACT[need]
            pc = (c[0] * im.width - g[0], c[1] * im.height - g[1])
            L = PALM * hand_length(name, view, side)

            def off(hand_angle, r=r, pc=pc, L=L):
                turn = prop_grip.rotation(r, hand_angle, tilt if r['grip'] == 'wrap' else 0.)
                return add(rot((L, 0.), hand_angle), rot(pc, turn))
            return (anchor, off, side)
    return None


def body_front(name, view, pose):
    """Side view: posed x of the torso's front edge at chest height."""
    J = view_of(name, view)['joints']
    c = _lerp2(tuple(J['neck']), tuple(J['waist']), .4)
    return pose['torso_point']((chest_front(name, view), c[1]))[0]


def palm(name, view, pose, side):
    w, a = pose['hands'][side]
    return add(w, rot((PALM * hand_length(name, view, side), 0.), a)), a


def take_offset(pose, v, side, hand_angle):
    """V0.5.2b: wrist to the grip point of the prop being taken or handed
    over (the palm centre; a plate rests just above it), by hand angle."""
    off = rot((PALM * hand_length(pose['name'], pose['view'], side), 0.), hand_angle)
    if pose.get('take') == 'support':
        off = (off[0], off[1] - PLATE_LIFT * v['body_height'])
    return off


def prop_socket(name, view, pose, prop_id, hand):
    """Where a held prop's grip point is on the pose (source pixels), the
    hand angle and the holding sides."""
    from cartoon.skeleton import prop_grip
    r = grip_of(prop_id)
    H = view_of(name, view)['body_height']
    if hand == 'both':
        (p1, _), (p2, _) = (palm(name, view, pose, s) for s in sc.SIDES[view])
        socket, hand_angle, holders = _lerp2(p1, p2, .5), 0., tuple(sc.SIDES[view])
    else:
        s = prop_grip.hand_sides(view, motion.lead_side(view))[hand]
        socket, hand_angle = palm(name, view, pose, s)
        holders = (s,)
    if r['grip'] == 'support':
        socket = (socket[0], socket[1] - PLATE_LIFT * H)
    return socket, hand_angle, holders


def held_prop(name, view, pose, prop_id, hand, size, k=1.):
    """A held prop drawn on the pose canvas, its layer slot and the hands
    whose fingers close over it. k: size factor (hold_items)."""
    from cartoon.skeleton import prop_grip
    r = grip_of(prop_id)
    v = view_of(name, view)
    H = v['body_height']
    im, g = prop_grip.scaled(prop_id, H * k)
    socket, hand_angle, holders = prop_socket(name, view, pose, prop_id, hand)
    turn = prop_grip.rotation(r, hand_angle, pose.get('prop_tilt', 0.) if r['grip'] == 'wrap' else 0.)
    image = _rigid(im, size, (g, socket, turn))
    z = v['z_order']
    if view == 'side':
        if hand == 'both' or holders[0] == 'near':
            slot = ('arm_near', 'before' if r['grip'] == 'handle' else 'after')
        elif r['grip'] != 'handle' and socket[0] > body_front(name, view, pose):
            slot = ('torso', 'after')          # far hand reaching in front of the body
        else:
            slot = ('arm_far', 'after')
    else:
        arms = [f'arm_{s}' for s in holders]
        last = max(arms, key=z.index)
        slot = (last, 'before' if r['grip'] == 'handle' else 'after')
    return {'image': image, 'slot': slot, 'socket': socket, 'angle': turn, 'record': r,
            'fingers': holders if r['grip'] == 'wrap' else ()}


def qa_prop(name, view, action, phase_i, amount_i, hold, posture=('stand', 0), seat=None):
    """Per held prop: share of it left visible by the layers drawn over it,
    and whether a holding hand touches it."""
    v = view_of(name, view)
    size = margin(v, posture)[1]
    pose = solve_pose(name, view, action, phase_i, amount_i, (0, 0), posture, seat, hold)
    layers = {item: render_item(name, view, item, pose, size) for item in v['z_order'] if item != 'head'}
    neck, neck2, ang = pose['neck']
    layers['head'] = _rigid(parts(name, view)['head'], size, (neck, neck2, ang))
    z = v['z_order']
    out = {}
    for pid, hand, k in hold_items(hold):
        pr = held_prop(name, view, pose, pid, hand, size, k)
        pa = np.asarray(pr['image'].getchannel('A')) >= 128
        item, when = pr['slot']
        later = z[z.index(item) + (1 if when == 'after' else 0):]
        cover = np.zeros(pa.shape, bool)
        for it in later:
            if pr['slot'][1] == 'before' or it != item:
                cover |= np.asarray(layers[it].getchannel('A')) >= 128
        touch = 0
        for side in (sc.SIDES[view] if hand == 'both' else (prop_holder(view, hand),)):
            hm = hand_mask(layers[f'arm_{side}'], pose, side, name, view).astype(np.uint8) * 255
            hm = np.asarray(Image.fromarray(hm).filter(ImageFilter.MaxFilter(5))) > 0
            touch += int((hm & (np.asarray(pr['image'].getchannel('A')) >= 32)).any())
        need = 2 if hand == 'both' else 1
        out[f'{pid}/{hand}'] = {'visible': float((pa & ~cover).sum() / max(1, pa.sum())), 'touching': touch >= need}
    return out


def prop_holder(view, hand):
    from cartoon.skeleton import prop_grip
    return prop_grip.hand_sides(view, motion.lead_side(view))[hand]


QA_PROP_VISIBLE = .45   # at least this share of a held prop stays in sight
# Prop uses and the movements (phase) they are checked in.
QA_HOLD_USES = {'drink': [('drink', 0), ('drink', 24)], 'phone': [('phone', 0)], 'stir': [('cook', 0), ('cook', 12)],
                'eat_from': [('eat', 0), ('eat', 24)], 'serve': [('serve', 0)]}


def qa_hold_poses(record, rig, view):
    """(action, phase, hand, posture) a held prop is checked in, for one view."""
    uses = record.get('uses', [])
    hand = 'both' if 'serve' in uses and record['grip'] == 'support' else 'lead'
    stand = ('stand', 0)
    out = [('idle', 0, hand, stand), ('walk', 12, hand, stand), ('talk', 18, hand, stand)]
    if record['grip'] == 'support':
        out.append(('idle', 0, 'other', stand))
    for use in uses:
        h = 'other' if use == 'eat_from' else 'both' if use == 'serve' else 'lead'
        out += [(act, ph, h, stand) for act, ph in QA_HOLD_USES.get(use, [])]
    if view in rig['capabilities'].get('postures', {}).get('sit', []):
        sit = ('sit', SETTLE_STEPS)
        out += [('idle', 0, hand if hand != 'both' else 'both', sit), ('talk', 18, hand, sit)]
        out += [(act, ph, 'other', sit) for act, ph in QA_HOLD_USES['eat_from'] if 'eat_from' in uses]
        out += [(act, ph, 'lead', sit) for act, ph in QA_HOLD_USES['drink'] if 'drink' in uses]
    return [p for p in out if view in motion.views_for(p[0], rig['body_type'], list(rig['views']))]


def qa_props(name, prop_ids=None):
    """Every approved hand prop in a character's hands, in every view it can
    hold props and every movement the prop is for (standing and seated): the
    prop must stay in sight, a hand must touch it and the body must hold
    together. Returns the report and the poses for a review picture."""
    from cartoon.skeleton import prop_grip
    rig = rig_of(name)
    H = {v: rig['views'][v]['body_height'] for v in rig['views']}
    problems, shots = [], []
    for pid in prop_ids or sorted(prop_grip.records()):
        r = prop_grip.approved(pid)
        if r is None:
            continue
        for view in rig['capabilities'].get('hold', []):
            for act, ph, hand, posture in qa_hold_poses(r, rig, view):
                hold = ((pid, hand),)
                seat = None
                if posture[0] == 'sit':
                    st = QA_SEATS['chair']
                    seat = tuple(round(c * H[view], 2) for c in st[:3]) + (st[3],)
                where = f'{name} {view} {act}{" seated" if seat else ""} phase {ph} ({pid}, {hand} hand)'
                try:
                    q = qa_prop(name, view, act, ph, AMOUNTS, hold, posture, seat)[f'{pid}/{hand}']
                    pose_image(name, view, act, ph, AMOUNTS, (0, 0), 'mouth_rest', None, posture, seat, hold)
                except ValueError as exc:
                    problems.append(f'{where}: {exc}')
                    continue
                if q['visible'] < QA_PROP_VISIBLE:
                    problems.append(f'{where}: only {q["visible"]:.0%} of the prop is in sight')
                if not q['touching']:
                    problems.append(f'{where}: the hand does not touch the prop')
                shots.append((name, view, act, ph, hold, posture, seat))
    return {'poses': len(shots) + len(problems), 'problems': problems}, shots


def hand_mask(arm_layer, pose, side, name, view):
    """Opaque arm pixels past the wrist (the hand), as a bool array."""
    w, a = pose['hands'][side]
    L = hand_length(name, view, side)
    hgt, wid = arm_layer.height, arm_layer.width
    ys, xs = np.mgrid[0:hgt, 0:wid]
    dx, dy = xs - (w[0] + PAD), ys - (w[1] + PAD)
    along = dx * math.cos(a) + dy * math.sin(a)
    near = dx * dx + dy * dy <= (1.6 * L) ** 2
    return (np.asarray(arm_layer.getchannel('A')) >= 128) & (along >= -.1 * L) & near


def fingers(arm_layer, pose, side, prop_image, name, view):
    """The hand drawn again over the prop where they overlap (a wrap grip)."""
    m = hand_mask(arm_layer, pose, side, name, view) & (np.asarray(prop_image.getchannel('A')) >= 32)
    arr = np.array(arm_layer)
    arr[..., 3] = np.where(m, arr[..., 3], 0)
    return Image.fromarray(arr, 'RGBA')


@lru_cache(maxsize=48)
def frown_layer(name, view, mouth):
    """Prefer supplied layers, otherwise reuse the source turnaround's lip painter."""
    from cartoon.skeleton import facial
    p = parts(name, view)
    if mouth + '_frown' in p:
        return p[mouth + '_frown']
    manifest = json.loads((RIGS[name][1] / 'character.json').read_text(encoding='utf-8'))
    source = manifest.get('source')
    if isinstance(source, dict):
        return facial.painted_frown(p, source.get('derived_from'), view, mouth)
    return p[mouth]


def head_pad(name, view):
    """Pixels of room on every side of head_image (a look's cap or turban)."""
    return round(LOOK_HEAD_PAD * view_of(name, view)['body_height']) if name in LOOKS else 0


@lru_cache(maxsize=16)
def look_extras(name, view):
    """A look's glasses, cap, turban, moustache, bindi or tilak on the padded
    head canvas (head_pad pixels of room on every side)."""
    from cartoon.skeleton import looks
    base, look = LOOKS[name]
    m = head_pad(name, view)
    p = {k: _padded(im, m) for k, im in parts(base, view).items() if k == 'head' or k.startswith('eyes_')}
    face = view_of(base, view)['face']
    if face and face.get('mouth_region'):
        x0, y0, x1, y1 = face['mouth_region']
        face = {**face, 'mouth_region': [x0 + m, y0 + m, x1 + m, y1 + m]}
    wardrobe = looks.read_wardrobe(str(RIGS[base][1]))
    marks = looks.landmarks(p, face, view)
    return looks.extras_layer(p['head'].size, view, look, marks, looks.hair_color(look, parts(base, view), wardrobe))


def _padded(im, m):
    if not m:
        return im
    out = Image.new('RGBA', (im.width + 2 * m, im.height + 2 * m))
    out.paste(im, (m, m))
    return out


@lru_cache(maxsize=64)
def head_image(name, view, mouth='mouth_rest', eyes=None):
    """Head part with the active mouth and eye sprites, before posing. A look's
    head carries its extras on a canvas head_pad pixels larger on every side."""
    im = _head_image(name, view, mouth, eyes)
    if name in LOOKS:
        extra = look_extras(name, view)
        if extra is not None:
            im = _padded(im, head_pad(name, view))
            im.alpha_composite(extra)
    return im


def _head_image(name, view, mouth, eyes):
    p = parts(name, view)
    v = view_of(name, view)
    im = p['head'].copy()
    if v['face'] and mouth:
        if v['face']['mouth_cut']:
            a = np.array(im)
            a[np.asarray(p['mouth_cut'].getchannel('A')) > 0] = 0
            im = Image.fromarray(a, 'RGBA')
        if isinstance(eyes, tuple):
            from cartoon.skeleton.facial import compose
            return compose(im, p, mouth, eyes, lambda: frown_layer(name, view, mouth))
        im.alpha_composite(p[mouth])
    if v['face'] and eyes:
        im.alpha_composite(p[eyes])
    return im


def pivot_head(phase):
    # Lead the shoulders with the gaze. Quantize exactly as pose_image does.
    return 'front' if 6 <= round(phase * PHASES) < 26 else 'side'


@lru_cache(maxsize=192)
def pose_image(name, view, action, phase_i, amount_i, head_i=(0, 0), mouth='mouth_rest', eyes=None,
               posture=('stand', 0), seat=None, hold=(), reach=None):
    below, above, pose, body = body_layers(name, view, action, phase_i, amount_i, head_i, posture, seat, hold, reach)
    out = below.copy()
    neck, neck2, ang = pose['neck']
    hv = pivot_head(phase_i / PHASES) if action == 'pivot' else view
    if hv != view:
        neck = tuple(view_of(name, hv)['joints']['neck'])
    hi = head_image(name, hv, mouth if hv != 'back' else None, eyes if hv != 'back' else None)
    m = (hi.width - parts(name, hv)['head'].width) // 2
    head = _rigid(hi, out.size, (add(neck, (m, m)), neck2, ang))
    out.alpha_composite(head)
    out.alpha_composite(above)
    check = out
    if body:
        # The body must hold together on its own; props are checked apart.
        check = body[0].copy()
        check.alpha_composite(head)
        check.alpha_composite(body[1])
    conn = connected(check, neck2)
    if conn < CONNECTED:
        raise ValueError(f'{name}/{view}/{action}: pose breaks the body apart ({conn:.4f} connected)')
    return out


@lru_cache(maxsize=256)
def sprite(name, view, height, facing, action, phase_i, amount_i, head_i=(0, 0), mouth='mouth_rest', eyes=None,
           posture=('stand', 0), seat=None, hold=(), reach=None):
    """Scaled sprite and its ground anchor (x, y) in sprite pixels. A seated
    or lying character keeps the anchor on the ground below its seat point."""
    v = view_of(name, view)
    im = pose_image(name, view, action, phase_i, amount_i, head_i, mouth, eyes, posture, seat, hold, reach)
    scale = height / v['body_height']
    im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.Resampling.LANCZOS)
    x = round((PAD + margin(v, posture)[0] + v['anchor_x']) * scale)
    y = round((PAD + v['ground']) * scale)
    if (view == 'side' or action == 'pivot') and facing == 'left':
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


def qa_pose(name, view, action, phase_i, amount_i, posture=('stand', 0), seat=None):
    """Attachment, connectivity and planted-foot error for one pose, plus
    the V0.5.1 contact measures: hand to IK target, hands together, seat."""
    v = view_of(name, view)
    size = margin(v, posture)[1]
    pose = solve_pose(name, view, action, phase_i, amount_i, (0, 0), posture, seat)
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
    out = pose_image(name, view, action, phase_i, amount_i, (0, 0), 'mouth_rest', None, posture, seat)
    H = v['body_height']
    reach = {s: length(sub(pose['arms'][s][1][2], t)) / H for s, t in pose.get('reach', {}).items()}
    q = {'joint_overlap': checks, 'min_overlap': min(checks.values()), 'foot_slip_px': slip,
         'connected': connected(out, neck2), 'reach': reach}
    if action == 'namaste':
        w = [dst[2] for src, dst in pose['arms'].values()]
        q['hands_apart'] = length(sub(w[0], w[1])) / H
    if posture[0] == 'sit' and posture[1] == SETTLE_STEPS:
        # Lowest painted pixel of the body right under the hip vs the seat.
        hip = pose['legs'][sc.SIDES[view][0]][2][0] if 'pelvis' in layers else pose['skirt_chain'][1][1]
        a = np.zeros(size[::-1], bool)
        for item in ('pelvis', 'leg_near', 'leg_far', 'skirt'):
            if item in layers:
                a |= np.asarray(layers[item].getchannel('A')) >= 128
        cx = round(hip[0] + PAD)
        cols = a[:, max(0, cx - round(.05 * H)):cx + round(.005 * H) + 1]
        rows = np.nonzero(cols.any(1))[0]
        seat_y = v['ground'] - seat[0] + PAD
        q['seat_gap'] = (float(rows.max()) - seat_y) / H if len(rows) else 1.
    return q


QA_MIN_OVERLAP = .12     # same joint-cover floor as the V0.4.17 turnaround rigs
QA_MAX_SLIP = 1.
QA_MAX_REACH = .035      # an IK hand within this many body heights of its target
QA_MAX_HANDS_APART = .07 # namaste: palms together
QA_MAX_SEAT_GAP = .035   # seated lap within this of the seat surface (above or below)
QA_SEATS = {'chair': (.30, 0., 0., 0.), 'low stool': (.18, 0., 0., 0.)}
QA_BED = (.30, -.12, -.42, -.2)
REACH_REQUIRED = {'namaste', 'eat'}   # pick may stop short (a long garment cannot bend far)


def qa_sweep(name, walk_step=6, other_step=12):
    """Every view x supported movement over a phase grid, and the postures.
    A broken pose (body falling apart) raises inside pose_image; weak joints,
    sliding feet, hands that miss and laps off the seat are listed."""
    rig = rig_of(name)
    caps = rig['capabilities']
    worst = {'min_overlap': 1., 'worst_joint': None, 'max_foot_slip_px': 0., 'min_connected': 1.,
             'max_reach': 0., 'max_hands_apart': 0., 'max_seat_gap': 0.}
    problems, count = [], 0

    def run(view, action, ph, posture=('stand', 0), seat=None, label=''):
        nonlocal count
        q = qa_pose(name, view, action, ph, AMOUNTS, posture, seat)
        count += 1
        where = f'{view} {action}{label} phase {ph}'
        joint = min(q['joint_overlap'], key=q['joint_overlap'].get)
        if q['min_overlap'] < worst['min_overlap']:
            worst.update(min_overlap=q['min_overlap'], worst_joint=f'{view}/{action}{label}/{ph}/{joint}')
        worst['max_foot_slip_px'] = max(worst['max_foot_slip_px'], q['foot_slip_px'])
        worst['min_connected'] = min(worst['min_connected'], q['connected'])
        if q['min_overlap'] < QA_MIN_OVERLAP:
            problems.append(f'{where}: {joint} is barely attached ({q["min_overlap"]:.2f})')
        if q['foot_slip_px'] > QA_MAX_SLIP:
            problems.append(f'{where}: planted foot slides {q["foot_slip_px"]:.1f}px')
        if action in REACH_REQUIRED:
            for s, d in q['reach'].items():
                worst['max_reach'] = max(worst['max_reach'], d)
                if d > QA_MAX_REACH:
                    problems.append(f'{where}: {s} hand misses its target by {d:.3f} body heights')
        if 'hands_apart' in q:
            worst['max_hands_apart'] = max(worst['max_hands_apart'], q['hands_apart'])
            if q['hands_apart'] > QA_MAX_HANDS_APART:
                problems.append(f'{where}: namaste hands {q["hands_apart"]:.3f} body heights apart')
        if 'seat_gap' in q:
            worst['max_seat_gap'] = max(worst['max_seat_gap'], abs(q['seat_gap']))
            if abs(q['seat_gap']) > QA_MAX_SEAT_GAP:
                problems.append(f'{where}: lap is {q["seat_gap"]:+.3f} body heights from the seat')

    for view in rig['views']:
        for action, views in caps.get('action_views', {a: list(rig['views']) for a in caps['actions']}).items():
            if view in views:
                for ph in range(0, PHASES, walk_step if action in ('walk', 'run') else other_step):
                    run(view, action, ph)
    H = {v: rig['views'][v]['body_height'] for v in rig['views']}
    for view in caps.get('postures', {}).get('sit', []):
        for label, st in QA_SEATS.items():
            seat = tuple(round(c * H[view], 2) for c in st[:3]) + (st[3],)
            for k in (0, 8, 16, 24):
                run(view, 'idle', 0, ('sit', k), seat, f' sitting down ({label})')
            for action in ('idle', 'talk', 'eat', 'namaste', 'give'):
                if action in caps['actions'] and view in caps['action_views'][action]:
                    for ph in range(0, PHASES, other_step):
                        run(view, action, ph, ('sit', SETTLE_STEPS), seat, f' seated ({label})')
    for view in caps.get('postures', {}).get('sleep', []):
        seat = tuple(round(c * H[view], 2) for c in QA_BED[:3]) + (QA_BED[3],)
        for k in (0, 8, 16, 24, 32):
            run(view, 'idle', 0, ('sleep', k), seat, ' lying down')
    return {'poses': count, **{k: (round(float(v), 4) if isinstance(v, float) else v) for k, v in worst.items()},
            'problems': problems}


def clear_caches():
    for f in (parts, chain_image, body_layers, frown_layer, head_image, pose_image, sprite, look_extras):
        f.cache_clear()


load_approved()
