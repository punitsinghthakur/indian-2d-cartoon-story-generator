"""One-time art preparation: cut existing turnaround art into standard parts.

This is the artist's step (cutting layers), not rigging: a cutting guide in
tools/standard_conversions/<id>.json says where to cut. The joints of the
resulting character are then found by auto_rig.py like any new drawing.
Side views reuse the project's own same-character cloth reconstruction behind
the arm (character_views / village_turnaround_rigs), so no other character's
art and no generated art is used. Faces reuse the registered mouth and eye
drawing of view_faces / view_eyes.

  python tools/convert_to_standard.py tools/standard_conversions/char_std_kid_boy.json
"""
import argparse, json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cartoon.skeleton import standard_character as sc

FACE_SHAPES = sc.SPEECH_SHAPES


def sources(name, view):
    """Original view art plus, for side views, the arm-free reconstruction."""
    from cartoon.views import character_views as cv
    from cartoon.rigs import village_turnaround_rigs as vt
    out = {'source': cv.source(name, view)}
    if view == 'side':
        if name in vt.RIGS:
            body, arm, leg, foot = vt.layers(name)
            repaired = body.copy()
            if leg is not None:
                repaired.alpha_composite(leg)
                out['leg'] = leg
        else:
            body, arm, leg, foot, _ = cv.side_layers(name)
            repaired = body.copy()
            repaired.alpha_composite(leg)
            repaired.alpha_composite(foot)
            out['leg'] = leg
        out.update(repaired=repaired, arm=arm, foot=foot)
    return out


def repair(im, pts, mode='v', other=None):
    """Paint over leftovers inside polygon `pts` (such as fingertips the arm
    removal left on the cloth) with the art's own pixels, so no new art is
    drawn. mode 'v': each column blends linearly between the pixels just
    above and below the polygon; 'left'/'right': each row repeats the pixel
    just outside the polygon on that side; 'above'/'below': each column
    repeats the pixel just outside it on that side; 'copy': the pixels of
    `other` (another layer of the same view, such as the untouched source)."""
    m = Image.new('L', im.size)
    ImageDraw.Draw(m).polygon([tuple(p) for p in pts], fill=255)
    m = np.asarray(m) > 0
    a = np.asarray(im).astype(float).copy()
    if mode == 'copy':
        a[m] = np.asarray(other).astype(float)[m]
    elif mode in ('left', 'right'):
        for y in np.where(m.any(1))[0]:
            xs = np.where(m[y])[0]
            x = xs.min() - 1 if mode == 'left' else xs.max() + 1
            if 0 <= x < a.shape[1]:
                a[y, xs] = a[y, x]
    elif mode in ('above', 'below'):
        for x in np.where(m.any(0))[0]:
            ys = np.where(m[:, x])[0]
            y = ys.min() - 1 if mode == 'above' else ys.max() + 1
            if 0 <= y < a.shape[0]:
                a[ys, x] = a[y, x]
    else:
        for x in np.where(m.any(0))[0]:
            ys = np.where(m[:, x])[0]
            top, bot = ys.min() - 1, ys.max() + 1
            if top < 0 or bot >= a.shape[0]:
                continue
            t = ((np.arange(top + 1, bot) - top) / (bot - top))[:, None]
            a[top + 1:bot, x] = a[top, x] * (1 - t) + a[bot, x] * t
    return Image.fromarray(np.uint8(np.round(a)), 'RGBA')


def poly_mask(size, pts, scale=3):
    m = Image.new('L', (size[0] * scale, size[1] * scale))
    ImageDraw.Draw(m).polygon([(x * scale, y * scale) for x, y in pts], fill=255)
    return m.resize(size, Image.Resampling.LANCZOS)


def region(spec, size, named=None):
    """Cut mask: rows/cols band, inside `poly`, outside every `minus` polygon.
    A polygon may be given by name from the view's "polys" table."""
    named = named or {}
    look = lambda p: named[p] if isinstance(p, str) else p
    spec = dict(spec)
    if 'poly' in spec:
        spec['poly'] = look(spec['poly'])
    spec['minus'] = [look(p) for p in spec.get('minus', [])]
    w, h = size
    m = np.full((h, w), 255, np.uint8)
    if 'rows' in spec:
        y0, y1 = spec['rows']
        m[:max(0, y0)] = 0
        m[y1 + 1:] = 0
    if 'cols' in spec:
        x0, x1 = spec['cols']
        m[:, :max(0, x0)] = 0
        m[:, x1 + 1:] = 0
    m = Image.fromarray(m, 'L')
    if 'poly' in spec:
        m = ImageChops.multiply(m, poly_mask(size, spec['poly']))
    for p in spec.get('minus', []):
        m = ImageChops.multiply(m, ImageChops.invert(poly_mask(size, p)))
    return m


def limb_piece(size, joints, piece, overlap):
    """Mask of one segment of a 3-joint limb, cut across each inner joint
    along the bisector of the two bones and overlapped by `overlap` px."""
    a, b, c = [np.array(p, float) for p in joints]
    yy, xx = np.mgrid[:size[1], :size[0]] + .5
    P = np.dstack([xx, yy])

    def side(j, u1, u2):
        n = u1 / np.linalg.norm(u1) + u2 / np.linalg.norm(u2)
        n /= np.linalg.norm(n)
        return (P - j) @ n
    sb = side(b, b - a, c - b)
    sc_ = side(c, c - b, c - b)
    if piece == 0:
        keep = sb <= overlap
    elif piece == 1:
        keep = (sb >= -overlap) & (sc_ <= overlap)
    else:
        keep = sc_ >= -overlap
    return Image.fromarray(np.uint8(keep) * 255, 'L')


def cut(im, m):
    out = im.copy()
    out.putalpha(ImageChops.multiply(im.getchannel('A'), m))
    return out


def fade(im, y0, y1):
    a = np.array(im)
    for y in range(y0, min(y1 + 1, a.shape[0])):
        a[y, :, 3] = np.uint8(a[y, :, 3] * max(0., (y1 - y) / max(1, y1 - y0)))
    a[y1 + 1:, :, 3] = 0
    return Image.fromarray(a, 'RGBA')


def drop_color(im, rule):
    """Clear pixels of one cloth colour (hue in degrees, saturation 0..1)
    that a cut polygon took from the garment behind a limb, such as skirt
    green around a hand."""
    hsv = np.asarray(im.convert('RGB').convert('HSV')).astype(float)
    hue, sat = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255
    (h0, h1), (s0, s1) = rule['hue'], rule.get('sat', (0, 1))
    a = np.array(im)
    a[(hue >= h0) & (hue <= h1) & (sat >= s0) & (sat <= s1), 3] = 0
    return Image.fromarray(a, 'RGBA')


def shade(im, k):
    a = np.array(im)
    a[..., :3] = np.uint8(a[..., :3].astype(float) * k)
    return Image.fromarray(a, 'RGBA')


def make_part(src, spec, named=None, limbs=None):
    im = src[spec.get('from', 'source')]
    m = region(spec, im.size, named)
    if 'limb' in spec:
        L = spec['limb']
        if isinstance(L.get('joints'), str):
            L = dict(L, joints=(limbs or {})[L['joints']])
        m = ImageChops.multiply(m, limb_piece(im.size, L['joints'], L['piece'], L.get('overlap', 7)))
    out = cut(im, m)
    for rule in spec.get('drop', []):
        out = drop_color(out, rule)
    if 'fade' in spec:
        out = fade(out, *spec['fade'])
    if 'shade' in spec:
        out = shade(out, spec['shade'])
    return out


def clip_to_head(im, src, head_alpha):
    """Keep sprite pixels on the head, or below it only where the drawing
    changes (an opening jaw): unchanged neck/collar must stay on the torso."""
    a = np.array(im)
    same = np.abs(a.astype(int) - np.asarray(src).astype(int)).max(2) <= 2
    a[same & (head_alpha == 0)] = 0
    return Image.fromarray(a, 'RGBA')


def face_sprites(name, view, size, head=None):
    """Registered mouths/eyes of the source face as full-canvas sprites."""
    out = _face_sprites(name, view, size)
    if head is None:
        return out
    from cartoon.views import character_views as cv
    src, ha = cv.source(name, view), np.asarray(head.getchannel('A'))
    for n in list(out):
        if n == 'mouth_cut':
            a = np.array(out[n])
            a[ha == 0] = 0
            out[n] = Image.fromarray(a, 'RGBA')
        elif n.startswith('mouth_'):
            out[n] = clip_to_head(out[n], src, ha)
    return out


def _face_sprites(name, view, size):
    from cartoon.views import character_views as cv
    from cartoon.views import view_faces as vf
    from cartoon.views import view_eyes as ve
    out = {}
    box = vf.FACES[view][name]['box']
    canvas = lambda: Image.new('RGBA', size)
    rest = canvas()
    rest.paste(cv.source(name, view).crop(box), box[:2])
    out['mouth_rest'] = rest
    for n, (o, w) in FACE_SHAPES.items():
        im = canvas()
        im.paste(vf.face_patch(name, view, o, w), box[:2])
        out[n] = im
    o, w = vf.quantize(vf.SCARED_REST)
    im = canvas()
    im.paste(vf.face_patch(name, view, o, w, 1), box[:2])
    out['mouth_scared'] = im
    cutm = canvas()
    ImageDraw.Draw(cutm).rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=(0, 0, 0, 255))
    out['mouth_cut'] = cutm
    src = cv.source(name, view)
    for n, lid, scared in (('eyes_half', 2, False), ('eyes_closed', ve.LIDS, False), ('eyes_scared', 0, True)):
        im = canvas()
        for i in range(len(ve.EYES[name][view])):
            b, patch = ve.eye_patch(name, view, i, lid, scared)
            # Keep only pixels the patch changes: the sprite is an overlay.
            orig = np.asarray(src.crop(b)).astype(int)
            new = np.asarray(patch)
            changed = np.abs(new.astype(int) - orig).max(2) > 2
            p = new.copy()
            p[~changed] = 0
            im.alpha_composite(Image.fromarray(p, 'RGBA'), b[:2])
        out[n] = im
    return out


def convert(spec_path, assets=ROOT / 'assets'):
    spec = json.loads(Path(spec_path).read_text(encoding='utf-8'))
    name = spec['id']
    folder = Path(assets) / sc.FOLDER / name
    folder.mkdir(parents=True, exist_ok=True)
    for view, vs in spec['views'].items():
        src = sources(spec['from'], view)
        for r in vs.get('repair', []):
            for layer in r['layers']:
                mode = 'copy' if 'from' in r else r.get('mode', 'v')
                src[layer] = repair(src[layer], r['poly'], mode, src.get(r.get('from')))
        vdir = folder / view
        vdir.mkdir(exist_ok=True)
        for p in vdir.glob('*.png'):
            p.unlink()
        made = {}
        for part, ps in vs['parts'].items():
            if 'copy' in ps:
                made[part] = shade(made[ps['copy']], ps.get('shade', 1.))
            else:
                made[part] = make_part(src, ps, vs.get('polys'), vs.get('limbs'))
        size = src['source'].size
        if view != 'back':
            made.update(face_sprites(spec['from'], view, size, made['head']))
        for part, im in made.items():
            # Fully transparent pixels black, as in the source art: no hidden
            # colour is kept and the PNG stays small.
            a = np.array(im)
            a[a[..., 3] == 0] = 0
            Image.fromarray(a, 'RGBA').save(vdir / f'{part}.png', optimize=True)
    manifest = {'schema': sc.SCHEMA, 'id': name, 'gender': spec['gender'], 'body_type': spec['body_type'],
                'description': spec['description'], 'views': list(spec['views']),
                'source': {'derived_from': spec['from'], 'method': 'cut from existing project turnaround art with tools/convert_to_standard.py; no new painting'}}
    if 'voice_style' in spec:
        manifest['voice_style'] = spec['voice_style']
    (folder / 'character.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return folder


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('spec', type=Path)
    print(convert(ap.parse_args().spec))


if __name__ == '__main__':
    main()
