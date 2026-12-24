"""V0.5.0 Universal Auto Rig Generator for standardized layered characters.

Input: assets/rig_characters/<id>/ in the standard_character/1 format.
Output: rig.json (joints, ground, height, proportions, layer order and
capabilities) plus a skeleton review picture. Nothing is measured by hand and
no character name appears in this file.

How joints are found, from the alpha of the parts themselves:
  elbow, wrist, knee, ankle   centre of the overlap of the two touching parts
  shoulder, hip               centre of the rounded top cap of the limb
  neck, waist                 centre of the overlap band between the parts
  long-garment ankle          centre of the top band of the visible foot
The result must still be looked at before approval: geometry that passes the
checks can be anatomically wrong if the drawing breaks the standard.
"""
import json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from cartoon.skeleton import standard_character as sc

GENERATOR = 'auto_rig/3'   # V0.5.2: views that hold hand props, drink and phone
RIG_SCHEMA = 'skeleton_rig/1'
ALPHA = 128


class RigError(ValueError):
    def __init__(self, problems):
        self.problems = list(problems)
        super().__init__('; '.join(self.problems))


def mask(im):
    return np.asarray(im.getchannel('A')) >= ALPHA


def bbox(m):
    ys, xs = np.nonzero(m)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def components(m, limit=64):
    """Sizes of connected opaque regions, largest first (4-connected)."""
    from PIL import ImageDraw as D
    # .copy(): an image sharing a numpy buffer is read-only and floodfill
    # would silently fill nothing.
    work = Image.fromarray(np.uint8(m) * 255, 'L').copy()
    sizes = []
    for _ in range(limit):
        a = np.array(work)
        ys, xs = np.nonzero(a == 255)
        if not len(xs):
            break
        D.floodfill(work, (int(xs[0]), int(ys[0])), 128, thresh=0)
        a = np.array(work)
        hit = a == 128
        sizes.append(int(hit.sum()))
        a[hit] = 0
        work = Image.fromarray(a, 'L').copy()
    if len(sizes) == limit and (np.array(work) == 255).any():
        sizes.append(int((np.array(work) == 255).sum()))   # the rest, as one more region
    return sorted(sizes, reverse=True)


def centroid(m):
    ys, xs = np.nonzero(m)
    return (float(xs.mean()) + .5, float(ys.mean()) + .5)


def overlap_joint(a, b, rows=None):
    """Centre of the shared pixels of two parts (optionally a row band)."""
    m = a & b
    if rows is not None:
        band = np.zeros_like(m)
        band[max(0, int(rows[0])):max(0, int(math.ceil(rows[1])))] = True
        m &= band
    n = int(m.sum())
    return (centroid(m) if n else None), n


def limb_axis(m, toward):
    """Principal axis oriented from the proximal end (nearest `toward`)."""
    ys, xs = np.nonzero(m)
    pts = np.c_[xs + .5, ys + .5]
    c = pts.mean(0)
    w, v = np.linalg.eigh(np.cov((pts - c).T))
    u = v[:, 1]
    if np.dot(np.asarray(toward) - c, u) > 0:
        u = -u
    n = np.array([-u[1], u[0]])
    return pts, c, u, n


def cap_center(m, toward):
    """Centre of the rounded proximal cap: the pivot of a hanging limb."""
    pts, c, u, n = limb_axis(m, toward)
    along = (pts - c) @ u
    across = (pts - c) @ n
    lo, hi = along.min(), along.max()
    length = hi - lo
    mid = (along > lo + .25 * length) & (along < lo + .75 * length)
    slices = np.floor(along[mid]).astype(int)
    widths = []
    for k in np.unique(slices):
        s = across[mid][slices == k]
        widths.append(s.max() - s.min())
    width = float(np.median(widths)) if widths else length * .3
    cap = min(width / 2, .4 * length)
    near = along <= lo + 2 * cap
    centre = (across[near].min() + across[near].max()) / 2
    p = c + u * (lo + cap) + n * centre
    return (float(p[0]), float(p[1])), width


def foot_top(m):
    """Ankle pivot of a foot whose leg is hidden by a long garment."""
    x0, y0, x1, y1 = bbox(m)
    band = np.zeros_like(m)
    band[y0:y0 + max(2, round((y1 - y0) * .35))] = True
    return centroid(m & band)


def angle_from_down(a, b):
    return abs(math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])))


def dist(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def default_z_order(view, body_type):
    s1, s2 = sc.SIDES[view]
    if view == 'side':
        far, near = 'far', 'near'
        if body_type == 'legs':
            return [f'arm_{far}', f'leg_{far}', f'foot_{far}', f'leg_{near}', f'foot_{near}', 'pelvis', 'torso', 'head', f'arm_{near}']
        return [f'arm_{far}', f'foot_{far}', f'foot_{near}', 'skirt', 'torso', 'head', f'arm_{near}']
    lower = ['leg_left', 'foot_left', 'leg_right', 'foot_right', 'pelvis'] if body_type == 'legs' else ['foot_left', 'foot_right', 'skirt']
    return lower + ['torso', 'arm_left', 'arm_right', 'head']


def item_of(part):
    """Render item that draws a body part (limb segments join one chain)."""
    for prefix, item in (('upper_arm_', 'arm_'), ('forearm_', 'arm_'), ('hand_', 'arm_'), ('thigh_', 'leg_'), ('shin_', 'leg_')):
        if part.startswith(prefix):
            return item + part[len(prefix):]
    return part


def rig_view(images, size, view, body_type, accessories):
    problems, warnings = [], []
    m = {n: mask(im) for n, im in images.items() if n != 'mouth_cut'}
    for n in sc.body_parts(view, body_type) + tuple(a['name'] for a in accessories):
        sizes = components(m[n])
        if not sizes:
            problems.append(f'{view}/{n}: no opaque pixels')
        elif sizes[0] < .97 * sum(sizes):
            problems.append(f'{view}/{n}: broken into separate pieces ({len(sizes)} regions); draw each part as one shape')
    if problems:
        raise RigError(problems)
    lower = 'pelvis' if body_type == 'legs' else 'skirt'
    head_box, torso_box, lower_box = bbox(m['head']), bbox(m['torso']), bbox(m[lower])
    J = {}

    def need(name, value, count, a, b):
        smaller = min(m[a].sum(), m[b].sum())
        if value is None or count < max(6, .002 * smaller):
            problems.append(f'{view}: {a} and {b} do not overlap at the {name} joint; extend {b} under {a}')
            return
        J[name] = value

    hh = head_box[3] - head_box[1]
    p, n = overlap_joint(m['head'], m['torso'], (head_box[3] - .4 * hh, head_box[3]))
    need('neck', p, n, 'head', 'torso')
    lh = lower_box[3] - lower_box[1]
    th = torso_box[3] - torso_box[1]
    p, n = overlap_joint(m['torso'], m[lower], (max(lower_box[1], torso_box[1] + .5 * th), lower_box[1] + .4 * lh))
    need('waist', p, n, 'torso', lower)
    if problems:
        raise RigError(problems)
    for s in sc.SIDES[view]:
        up, fo, ha = f'upper_arm_{s}', f'forearm_{s}', f'hand_{s}'
        if (m[up] & m['torso']).sum() < 6:
            problems.append(f'{view}: {up} does not touch the torso at the shoulder')
        J[f'shoulder_{s}'], _ = cap_center(m[up], J['neck'])
        for name, a, b in ((f'elbow_{s}', up, fo), (f'wrist_{s}', fo, ha)):
            p, n = overlap_joint(m[a], m[b])
            if p is not None and n > .6 * min(m[a].sum(), m[b].sum()):
                problems.append(f'{view}: {a} and {b} overlap too much to find the {name.split("_")[0]}; overlap only at the joint')
            else:
                need(name, p, n, a, b)
        foot = f'foot_{s}'
        if body_type == 'legs':
            th_, sh = f'thigh_{s}', f'shin_{s}'
            if (m[th_] & m['pelvis']).sum() < 6:
                problems.append(f'{view}: {th_} does not touch the pelvis at the hip')
            J[f'hip_{s}'], _ = cap_center(m[th_], J['waist'])
            for name, a, b in ((f'knee_{s}', th_, sh), (f'ankle_{s}', sh, foot)):
                p, n = overlap_joint(m[a], m[b])
                if p is not None and n > .6 * min(m[a].sum(), m[b].sum()):
                    problems.append(f'{view}: {a} and {b} overlap too much to find the {name.split("_")[0]}')
                else:
                    need(name, p, n, a, b)
        else:
            J[f'ankle_{s}'] = foot_top(m[foot])
    if problems:
        raise RigError(problems)
    feet = [f'foot_{s}' for s in sc.SIDES[view]]
    ground = max(bbox(m[f])[3] for f in feet)
    union = np.zeros_like(m['head'])
    for n in sc.body_parts(view, body_type):
        union |= m[n]
    top = bbox(union)[1]
    H = ground - top
    if H < sc.MIN_BODY_HEIGHT:
        problems.append(f'{view}: body is {H}px tall; draw at least {sc.MIN_BODY_HEIGHT}px from head to feet')
    for f in feet:
        if ground - bbox(m[f])[3] > .04 * H:
            problems.append(f'{view}: {f} is not standing on the ground line in the rest pose')
    # Rest pose: limbs hang, head above torso above hips.
    for s in sc.SIDES[view]:
        for a, b, limit in ((f'shoulder_{s}', f'elbow_{s}', 45), (f'elbow_{s}', f'wrist_{s}', 50)) + (((f'hip_{s}', f'knee_{s}', 35), (f'knee_{s}', f'ankle_{s}', 35)) if body_type == 'legs' else ()):
            if angle_from_down(J[a], J[b]) > limit:
                problems.append(f'{view}: {a}->{b} is {angle_from_down(J[a], J[b]):.0f} degrees from hanging down; the standard rest pose needs relaxed straight limbs')
    if not (J['neck'][1] < J['waist'][1] < ground):
        problems.append(f'{view}: neck, waist and feet are not in head-to-feet order')
    lengths = {}
    for s in sc.SIDES[view]:
        lengths[f'upper_arm_{s}'] = dist(J[f'shoulder_{s}'], J[f'elbow_{s}'])
        lengths[f'forearm_{s}'] = dist(J[f'elbow_{s}'], J[f'wrist_{s}'])
        if body_type == 'legs':
            lengths[f'thigh_{s}'] = dist(J[f'hip_{s}'], J[f'knee_{s}'])
            lengths[f'shin_{s}'] = dist(J[f'knee_{s}'], J[f'ankle_{s}'])
    for k, v in lengths.items():
        if v < .05 * H:
            problems.append(f'{view}: {k} is only {v:.1f}px long; joints are too close together')
    s1, s2 = sc.SIDES[view]
    for base in ('upper_arm', 'forearm') + (('thigh', 'shin') if body_type == 'legs' else ()):
        a, b = lengths[f'{base}_{s1}'], lengths[f'{base}_{s2}']
        if abs(a - b) > .25 * max(a, b):
            problems.append(f'{view}: {base} lengths differ too much ({a:.0f} vs {b:.0f}px)')
    if problems:
        raise RigError(problems)
    # Distance-driven gait, in this view's own pixels.
    leg = (lengths[f'thigh_{s1}'] + lengths[f'shin_{s1}']) if body_type == 'legs' else None
    if body_type == 'legs':
        stride, lift = .48 * leg, .14 * leg
    else:
        stride, lift = .05 * H, .012 * H
    anchor_x = sum(J[f'ankle_{s}'][0] for s in sc.SIDES[view]) / 2
    face = {}
    req, opt = sc.face_parts(view)
    if req:
        hx0, hy0, hx1, hy1 = head_box
        margin = .1 * max(hx1 - hx0, hy1 - hy0)
        mouths = [n for n in req + opt if n.startswith('mouth_') and n != 'mouth_cut' and n in images]
        region = None
        for n in mouths:
            al = np.asarray(images[n].getchannel('A')) > 0
            b = bbox(al)
            region = b if region is None else [min(region[0], b[0]), min(region[1], b[1]), max(region[2], b[2]), max(region[3], b[3])]
        if not (hx0 - margin <= region[0] and region[2] <= hx1 + margin and hy0 - margin <= region[1] and region[3] <= hy1 + margin):
            problems.append(f'{view}: mouth sprites are outside the head')
        eyes = [n for n in sc.EYES_OPTIONAL if n in images]
        for n in eyes:
            b = bbox(np.asarray(images[n].getchannel('A')) > 0)
            if not (hx0 - margin <= b[0] and b[2] <= hx1 + margin and hy0 - margin <= b[1] and b[3] <= hy1 + margin):
                problems.append(f'{view}: {n} is outside the head')
        face = {'mouths': mouths, 'eyes': eyes, 'mouth_cut': 'mouth_cut' in images, 'mouth_region': region}
    z = default_z_order(view, body_type)
    for a in accessories:
        if a['above'] == 'back':
            z.insert(0, a['name'])
        elif a['above'] == 'front':
            z.append(a['name'])
        else:
            z.insert(z.index(item_of(a['above'])) + 1, a['name'])
    if problems:
        raise RigError(problems)
    return {'size': list(size), 'joints': {k: [round(v[0], 2), round(v[1], 2)] for k, v in J.items()},
            'ground': int(ground), 'top': int(top), 'body_height': int(H), 'anchor_x': round(anchor_x, 2),
            'lengths': {k: round(v, 2) for k, v in lengths.items()},
            'proportions': {'head': round((J['neck'][1] - top) / H, 3), 'legs': round((ground - J['waist'][1]) / H, 3)},
            'stride': round(stride, 2), 'lift': round(lift, 2), 'z_order': z, 'face': face,
            'accessories': {a['name']: {'parent': a['parent']} for a in accessories}}, warnings


sha = sc.file_sha


def build(folder):
    """Infer the complete rig; raises RigError listing every problem found."""
    folder = Path(folder)
    try:
        manifest = sc.read_manifest(folder)
    except sc.FormatError as exc:
        raise RigError([str(exc)]) from exc
    views, problems, warnings, files = {}, [], [], {}
    for view in manifest['views']:
        try:
            images, size = sc.load_view(folder, view, manifest)
            acc = [a for a in manifest.get('accessories', []) if a['view'] == view]
            views[view], w = rig_view(images, size, view, manifest['body_type'], acc)
            warnings += w
            views[view]['parts'] = {n: {'file': f'{view}/{n}.png', 'sha256': sha(folder / view / f'{n}.png')} for n in sorted(images)}
        except sc.FormatError as exc:
            problems.append(str(exc))
        except RigError as exc:
            problems += exc.problems
    if problems:
        raise RigError(problems)
    hs = [v['body_height'] for v in views.values()]
    if max(hs) > 1.06 * min(hs):
        raise RigError([f'views have different body heights {hs}; draw every view at the same scale'])
    faces = [v['face'] for v in views.values() if v['face']]
    from cartoon.skeleton.skeleton_motion import ACTIONS, POSTURES, views_for, posture_views
    action_views = {a: views_for(a, manifest['body_type'], list(views)) for a in ACTIONS}
    action_views = {a: vs for a, vs in action_views.items() if vs}
    actions = list(action_views)
    postures = {p: posture_views(p, manifest['body_type'], list(views)) for p in POSTURES}
    postures = {p: vs for p, vs in postures.items() if vs}
    expressions = ['neutral']
    if all({'eyes_scared'} <= set(f['eyes']) and 'mouth_scared' in f['mouths'] for f in faces):
        expressions.append('scared')
    blink = all('eyes_closed' in f['eyes'] for f in faces)
    rig = {'schema': RIG_SCHEMA, 'generator': GENERATOR, 'id': manifest['id'], 'status': 'draft',
           'gender': manifest['gender'], 'body_type': manifest['body_type'],
           'description': manifest.get('description', ''),
           'manifest_sha256': sha(folder / 'character.json'), 'views': views,
           'capabilities': {'actions': actions, 'action_views': action_views, 'postures': postures,
                            'hold': [v for v in views if v in ('side', 'front')],
                            'expressions': expressions, 'views': list(views), 'blink': blink,
                            'visemes': sorted(set.intersection(*(set(f['mouths']) for f in faces)))},
           'warnings': warnings}
    if 'voice_style' in manifest:
        rig['voice_style'] = manifest['voice_style']
    return rig


def review_image(folder, rig, scale=2):
    """Rest pose of every view with joints, bones and mouth region drawn."""
    folder = Path(folder)
    tiles = []
    for view, v in rig['views'].items():
        w, h = v['size']
        im = Image.new('RGBA', (w, h))
        for item in v['z_order']:
            for part in v['parts']:
                if item_of(part) == item and not part.startswith(('mouth_', 'eyes_')):
                    with Image.open(folder / v['parts'][part]['file']) as p:
                        im.alpha_composite(p.convert('RGBA'))
        if v['face']:
            with Image.open(folder / view / 'mouth_rest.png') as p:
                im.alpha_composite(p.convert('RGBA'))
        big = Image.new('RGB', (w * scale + 20, h * scale + 40), (96, 124, 140))
        big.paste(im.resize((w * scale, h * scale), Image.Resampling.LANCZOS), (10, 30), im.resize((w * scale, h * scale), Image.Resampling.LANCZOS))
        d = ImageDraw.Draw(big)
        P = lambda p: (10 + p[0] * scale, 30 + p[1] * scale)
        J = v['joints']
        bones = [('neck', 'waist')]
        for s in sc.SIDES[view]:
            bones += [(f'shoulder_{s}', f'elbow_{s}'), (f'elbow_{s}', f'wrist_{s}')]
            bones += [(f'hip_{s}', f'knee_{s}'), (f'knee_{s}', f'ankle_{s}')] if rig['body_type'] == 'legs' else []
        for a, b in bones:
            d.line((*P(J[a]), *P(J[b])), fill=(255, 255, 255), width=3)
        for k, p in J.items():
            x, y = P(p)
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(255, 40, 40), outline=(0, 0, 0))
        d.line((10, 30 + v['ground'] * scale, 10 + w * scale, 30 + v['ground'] * scale), fill=(255, 160, 0), width=2)
        if v['face']:
            r = v['face']['mouth_region']
            d.rectangle((*P(r[:2]), *P(r[2:])), outline=(255, 0, 255), width=2)
        d.text((12, 8), f"{view}  H={v['body_height']}px  stride={v['stride']}", fill=(255, 255, 255))
        tiles.append(big)
    out = Image.new('RGB', (sum(t.width for t in tiles), max(t.height for t in tiles)), (96, 124, 140))
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width
    path = folder / 'review-skeleton.png'
    out.save(path)
    return path


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description='Infer a skeleton rig for a standardized character folder.')
    ap.add_argument('folder', type=Path)
    a = ap.parse_args(argv)
    try:
        rig = build(a.folder)
    except RigError as exc:
        print('\n'.join(exc.problems))
        return 2
    write_json(a.folder / 'rig.json', rig)
    print(f'Wrote {a.folder / "rig.json"}; review {review_image(a.folder, rig)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
