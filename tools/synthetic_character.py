"""Procedural standardized characters with known joints (tests and examples).

Draws simple outlined capsules in the standard_character/1 layout so the auto
rig can be measured against ground truth for any body proportions. These are
test figures, not production art.

  python tools/synthetic_character.py OUT_DIR --id char_test_tall --body-type legs
"""
import argparse, json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cartoon.skeleton import standard_character as sc

DEFAULT = dict(height=480, head=.22, shoulder=.16, torso=.30, upper_arm=.17, forearm=.15, hand=.07,
               thigh=.22, shin=.20, limb=.028, body_width=.20, skirt_hem=.08)
SKIN, INK = (226, 160, 112, 255), (45, 24, 16, 255)
CLOTH, PANTS, SHOE, HAIR = (40, 120, 190, 255), (60, 70, 140, 255), (90, 50, 30, 255), (40, 28, 20, 255)


def shade(c, k=.82):
    return tuple(int(v * k) for v in c[:3]) + (255,)


def capsule(size, a, b, r, fill):
    im = Image.new('RGBA', size)
    d = ImageDraw.Draw(im)
    for w, col in ((r + 1.6, INK), (r, fill)):
        d.line((a, b), fill=col, width=round(2 * w))
        for p in (a, b):
            d.ellipse((p[0] - w, p[1] - w, p[0] + w, p[1] + w), fill=col)
    return im


def blob(size, box, fill, kind='ellipse', radius=0):
    im = Image.new('RGBA', size)
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = box
    if kind == 'ellipse':
        d.ellipse((x0 - 2, y0 - 2, x1 + 2, y1 + 2), fill=INK)
        d.ellipse(box, fill=fill)
    elif kind == 'poly':
        d.polygon(box, fill=fill, outline=INK, width=2)
    else:
        d.rounded_rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), radius=radius + 2, fill=INK)
        d.rounded_rectangle(box, radius=radius, fill=fill)
    return im


def face(size, view, mouth, eye_centres, mouth_c, unit):
    """Mouth/eye sprites drawn on transparent canvas (overlay semantics)."""
    im = Image.new('RGBA', size)
    d = ImageDraw.Draw(im)
    x, y = mouth_c
    w = unit * (.9 if view == 'front' else .55)
    shapes = {'mouth_rest': ('arc', 1, 1), 'mouth_closed': ('line', 1, 0), 'mouth_open': ('oval', 1, .55),
              'mouth_small': ('oval', .7, .3), 'mouth_wide': ('oval', 1.1, 1.), 'mouth_spread': ('oval', 1.4, .35),
              'mouth_round': ('oval', .55, .6), 'mouth_scared': ('oval', .8, .45)}
    if mouth in shapes:
        kind, sx, sy = shapes[mouth]
        if kind == 'arc':
            d.arc((x - w, y - w * .6, x + w, y + w * .6), 20, 160, fill=INK, width=3)
        elif kind == 'line':
            d.line((x - w, y, x + w, y), fill=INK, width=3)
        else:
            d.ellipse((x - w * sx, y - w * sy, x + w * sx, y + w * sy), fill=(110, 30, 30, 255), outline=INK, width=2)
    else:
        for ex, ey in eye_centres:
            r = unit * .45
            if mouth == 'eyes_closed':
                d.ellipse((ex - r - 1, ey - r - 1, ex + r + 1, ey + r + 1), fill=SKIN)
                d.line((ex - r, ey, ex + r, ey), fill=INK, width=3)
            elif mouth == 'eyes_half':
                d.chord((ex - r, ey - r, ex + r, ey + r), 180, 360, fill=SKIN, outline=INK, width=2)
            elif mouth == 'eyes_scared':
                d.ellipse((ex - r * 1.2, ey - r * 1.2, ex + r * 1.2, ey + r * 1.2), fill=(255, 255, 255, 255), outline=INK, width=2)
                d.ellipse((ex - r * .3, ey - r * .3, ex + r * .3, ey + r * .3), fill=INK)
    return im


def make_view(folder, view, body_type, p, accessory=False):
    """Draw one view; return ground-truth joints (canvas pixels)."""
    H = p['height']
    margin = 40
    W = round(H * .62) + 2 * margin if view != 'side' else round(H * .45) + 2 * margin
    size = (W, H + 2 * margin)
    cx = W / 2
    top = margin
    ground = margin + H
    r = H * p['limb']
    head_h = H * p['head']
    neck = (cx, top + head_h + H * .015)
    shoulder_y = neck[1] + H * .04
    waist = (cx, shoulder_y + H * p['torso'])
    bw = H * p['body_width']
    out, J = {}, {'neck': neck, 'waist': waist}
    s1, s2 = sc.SIDES[view]
    # Head with neck stub; torso; pelvis or skirt.
    head = capsule(size, (cx, top + head_h * .8), (cx, neck[1] + 6), r * 1.1, SKIN)
    head.alpha_composite(blob(size, (cx - head_h * .42, top, cx + head_h * .42, top + head_h), SKIN))
    hair = blob(size, (cx - head_h * .44, top - 2, cx + head_h * .44, top + head_h * .45), HAIR)
    head.alpha_composite(hair)
    out['head'] = head
    torso_top = neck[1] - 4
    out['torso'] = blob(size, (cx - bw / 2, torso_top, cx + bw / 2, waist[1] + 10), CLOTH, 'round', round(bw * .25))
    hip_y = waist[1] + H * .045
    if body_type == 'legs':
        out['pelvis'] = blob(size, (cx - bw * .52, waist[1] - 10, cx + bw * .52, hip_y + r * 1.4), PANTS, 'round', 8)
    else:
        hem = ground - H * p['skirt_hem'] * .4
        out['skirt'] = blob(size, [(cx - bw * .45, waist[1] - 10), (cx + bw * .45, waist[1] - 10), (cx + bw * .75, hem), (cx - bw * .75, hem)], PANTS, 'poly')
    for i, s in enumerate((s1, s2)):
        if view == 'side':
            dx = 0 if s == 'near' else -r * .4
            col = SKIN if s == 'near' else shade(SKIN)
            sleeve = CLOTH if s == 'near' else shade(CLOTH)
            S = (cx + dx, shoulder_y + r)
            Hp = (cx + dx, hip_y)
        else:
            sign = -1 if s == 'left' else 1
            col, sleeve = SKIN, CLOTH
            S = (cx + sign * (bw / 2 - r * .3), shoulder_y + r)
            Hp = (cx + sign * bw * .24, hip_y)
        E = (S[0] + (H * .012 if view == 'side' else sign * H * .02), S[1] + H * p['upper_arm'])
        Wr = (E[0] + (H * .01 if view == 'side' else sign * H * .01), E[1] + H * p['forearm'])
        hand_end = (Wr[0], Wr[1] + H * p['hand'])
        out[f'upper_arm_{s}'] = capsule(size, S, E, r * 1.25, sleeve)
        out[f'forearm_{s}'] = capsule(size, E, Wr, r, col)
        out[f'hand_{s}'] = capsule(size, Wr, hand_end, r, col)
        J.update({f'shoulder_{s}': S, f'elbow_{s}': E, f'wrist_{s}': Wr})
        foot_r = r * 1.05
        A = (Hp[0], ground - foot_r - 1)
        if body_type == 'legs':
            K = (Hp[0] + (H * .01 if view == 'side' else 0), Hp[1] + H * p['thigh'])
            A = (Hp[0], ground - foot_r - 1)
            leg_col = PANTS if view == 'side' and s == 'near' else (shade(PANTS) if view == 'side' else PANTS)
            out[f'thigh_{s}'] = capsule(size, Hp, K, r * 1.35, leg_col)
            out[f'shin_{s}'] = capsule(size, K, A, foot_r, col)
            J.update({f'hip_{s}': Hp, f'knee_{s}': K})
        if view == 'side':
            heel, toe = A, (A[0] + H * .07, A[1])
        else:
            heel, toe = (A[0] - H * .045, A[1]), (A[0] + H * .045, A[1])
        out[f'foot_{s}'] = capsule(size, heel, toe, foot_r, SHOE if (view != 'side' or s == 'near') else shade(SHOE))
        J[f'ankle_{s}'] = A
    if view != 'back':
        unit = head_h * .12
        if view == 'front':
            eyes = [(cx - head_h * .14, top + head_h * .45), (cx + head_h * .14, top + head_h * .45)]
            mouth_c = (cx, top + head_h * .72)
        else:
            eyes = [(cx + head_h * .22, top + head_h * .45)]
            mouth_c = (cx + head_h * .28, top + head_h * .72)
        for n in sc.MOUTH_REQUIRED + sc.MOUTH_OPTIONAL + sc.EYES_OPTIONAL:
            out[n] = face(size, view, n, eyes, mouth_c, unit)
        # Painted open eyes on the head itself.
        d = ImageDraw.Draw(out['head'])
        for ex, ey in eyes:
            d.ellipse((ex - unit * .4, ey - unit * .4, ex + unit * .4, ey + unit * .4), fill=(255, 255, 255, 255), outline=INK, width=2)
            d.ellipse((ex - unit * .15, ey - unit * .15, ex + unit * .15, ey + unit * .15), fill=INK)
    if accessory:
        out['acc_scarf'] = capsule(size, (cx - bw * .3, shoulder_y + 4), (cx + bw * .3, shoulder_y + 14), r * .8, (220, 60, 60, 255))
    vdir = Path(folder) / view
    vdir.mkdir(parents=True, exist_ok=True)
    for n, im in out.items():
        im.save(vdir / f'{n}.png')
    return {k: (round(v[0], 2), round(v[1], 2)) for k, v in J.items()}


def make_character(folder, name, body_type='legs', views=('side', 'front'), accessory=False, **proportions):
    p = {**DEFAULT, **proportions}
    folder = Path(folder) / name
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {'schema': sc.SCHEMA, 'id': name, 'gender': 'female', 'body_type': body_type,
                'description': 'Procedural test figure', 'views': list(views)}
    if accessory:
        manifest['accessories'] = [{'name': 'acc_scarf', 'view': 'side', 'parent': 'torso', 'above': 'torso'}]
    (folder / 'character.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    truth = {v: make_view(folder, v, body_type, p, accessory and v == 'side') for v in views}
    return folder, truth


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out', type=Path)
    ap.add_argument('--id', default='char_test_figure')
    ap.add_argument('--body-type', choices=sc.BODY_TYPES, default='legs')
    ap.add_argument('--height', type=int, default=480)
    a = ap.parse_args()
    folder, truth = make_character(a.out, a.id, a.body_type, height=a.height)
    print(folder)
    print(json.dumps(truth, indent=1))


if __name__ == '__main__':
    main()
