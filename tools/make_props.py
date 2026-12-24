"""V0.5.2: draw the hand props the project has no painting for.

    python tools/make_props.py            # writes the PNGs and registers them

Mobile phone, steel glass (tumbler), iron kadhai with sabzi and a steel
ladle (karchi), drawn with flat shapes, soft gradients and the dark outline
of the painted props. No paid service, no generated art. Each PNG has a
transparent border. Replacing a picture later only needs a new grip review
(tools/grip_prop.py), no code change.
"""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'assets' / 'props' / 'general'
SS = 4                                  # supersampling, then LANCZOS down
INK = (40, 28, 22, 255)                 # outline colour of the painted props
STEEL = [(0., (112, 120, 128)), (.22, (206, 213, 219)), (.36, (247, 249, 250)), (.62, (176, 184, 192)), (1., (104, 110, 118))]
IRON = [(0., (40, 37, 35)), (.30, (92, 86, 81)), (.45, (120, 113, 106)), (.75, (58, 54, 51)), (1., (30, 28, 27))]

ORIGIN = 'procedural 2D art (tools/make_props.py), V0.5.2'
PROPS = {
    'prop_mobile_phone': 'mobile phone',
    'prop_steel_glass': 'steel glass (tumbler)',
    'prop_kadhai': 'iron kadhai with sabzi',
    'prop_ladle': 'steel ladle (karchi)',
}


def s(v):
    return tuple(round(c * SS) for c in v)


def gradient(size, stops, axis=0):
    """RGBA image graded along x (axis 0) or y (axis 1) through colour stops."""
    w, h = size
    n = w if axis == 0 else h
    t = np.linspace(0., 1., n)
    pos = [p for p, _ in stops]
    rgb = np.stack([np.interp(t, pos, [c[i] for _, c in stops]) for i in range(3)], -1)
    line = np.concatenate([rgb, np.full((n, 1), 255.)], -1).astype(np.uint8)
    arr = np.broadcast_to(line[None, :, :], (h, w, 4)) if axis == 0 else np.broadcast_to(line[:, None, :], (h, w, 4))
    return Image.fromarray(np.ascontiguousarray(arr), 'RGBA')


def mask(size, fn):
    m = Image.new('L', (size[0] * SS, size[1] * SS), 0)
    fn(ImageDraw.Draw(m))
    return m


def paint(base, m, src):
    base.paste(src, (0, 0), m)


def solid(size, colour):
    return Image.new('RGBA', (size[0] * SS, size[1] * SS), colour)


def outlined(size, shapes, width=5):
    """shapes: [(mask, fill image)] bottom first; one ink outline round all."""
    W, H = size[0] * SS, size[1] * SS
    union = Image.new('L', (W, H), 0)
    for m, _ in shapes:
        union = Image.fromarray(np.maximum(np.asarray(union), np.asarray(m)))
    k = 2 * round(width * SS / 2) + 1
    out = Image.new('RGBA', (W, H))
    out.paste(Image.new('RGBA', (W, H), INK), (0, 0), union.filter(ImageFilter.MaxFilter(k)))
    for m, fill in shapes:
        paint(out, m, fill)
    return out


def line_mask(size, fn, width):
    return mask(size, lambda d: fn(d, round(width * SS)))


def finish(im, size, pad=0):
    im = im.resize(size, Image.Resampling.LANCZOS)
    if pad:
        out = Image.new('RGBA', (size[0] + 2 * pad, size[1] + 2 * pad))
        out.alpha_composite(im, (pad, pad))
        im = out
    return im


def phone():
    size = (200, 380)
    body = mask(size, lambda d: d.rounded_rectangle(s((14, 14, 186, 366)), radius=28 * SS, fill=255))
    screen = mask(size, lambda d: d.rounded_rectangle(s((27, 50, 173, 326)), radius=10 * SS, fill=255))
    shine = mask(size, lambda d: d.polygon([s(p) for p in ((27, 150), (173, 70), (173, 120), (27, 200))], fill=255))
    shine = Image.fromarray(np.minimum(np.asarray(shine), np.asarray(screen)) // 4)
    slot = mask(size, lambda d: d.rounded_rectangle(s((80, 28, 118, 34)), radius=3 * SS, fill=255))
    cam = mask(size, lambda d: d.ellipse(s((128, 25, 138, 35)), fill=255))
    bar = mask(size, lambda d: d.rounded_rectangle(s((74, 342, 126, 348)), radius=3 * SS, fill=255))
    big = (size[0] * SS, size[1] * SS)
    im = outlined(size, [(body, gradient(big, [(0., (24, 26, 31)), (.5, (58, 62, 72)), (1., (22, 24, 28))])),
                         (screen, gradient(big, [(0., (88, 160, 214)), (.55, (46, 104, 160)), (1., (26, 60, 104))], axis=1))])
    for m, c in ((shine, (255, 255, 255, 255)), (slot, (90, 94, 104, 255)), (cam, (12, 14, 18, 255)), (bar, (120, 124, 132, 255))):
        paint(im, m, solid(size, c))
    return finish(im, size)


def glass():
    size = (240, 360)
    big = (size[0] * SS, size[1] * SS)

    def body(d):
        d.polygon([s(p) for p in ((22, 40), (218, 40), (196, 330), (44, 330))], fill=255)
        d.ellipse(s((44, 316, 196, 344)), fill=255)

    b = mask(size, body)
    rim = mask(size, lambda d: d.ellipse(s((20, 22, 220, 58)), fill=255))
    inside = mask(size, lambda d: d.ellipse(s((30, 28, 210, 54)), fill=255))
    water = mask(size, lambda d: d.ellipse(s((38, 34, 202, 54)), fill=255))
    band = mask(size, lambda d: d.polygon([s(p) for p in ((40, 290), (200, 290), (197, 318), (43, 318))], fill=255))
    stripe = mask(size, lambda d: d.polygon([s(p) for p in ((70, 64), (88, 64), (96, 300), (80, 300))], fill=255))
    im = outlined(size, [(b, gradient(big, STEEL)), (rim, gradient(big, STEEL))])
    paint(im, inside, gradient(big, [(0., (96, 104, 112)), (1., (150, 158, 166))]))
    paint(im, water, gradient(big, [(0., (126, 176, 206)), (.5, (176, 214, 234)), (1., (116, 164, 196))]))
    paint(im, band, gradient(big, [(0., (98, 104, 112)), (.35, (180, 188, 196)), (1., (92, 98, 106))]))
    im.paste(Image.new('RGBA', big, (255, 255, 255, 255)), (0, 0), Image.fromarray(np.asarray(stripe) * 2 // 5))
    return finish(im, size)


def kadhai():
    size = (460, 250)
    big = (size[0] * SS, size[1] * SS)

    def bowl(d):
        d.pieslice(s((40, -40, 420, 226)), 0, 180, fill=255)

    b = mask(size, bowl)
    rim = mask(size, lambda d: d.ellipse(s((34, 70, 426, 120)), fill=255))
    food = mask(size, lambda d: d.ellipse(s((52, 76, 408, 114)), fill=255))
    handles = line_mask(size, lambda d, w: (d.arc(s((6, 72, 64, 128)), 90, 270, fill=255, width=w),
                                            d.arc(s((396, 72, 454, 128)), 270, 90, fill=255, width=w)), 11)
    im = outlined(size, [(handles, gradient(big, IRON)), (b, gradient(big, IRON)), (rim, gradient(big, IRON))])
    paint(im, food, gradient(big, [(0., (196, 112, 28)), (.5, (236, 168, 52)), (1., (190, 104, 26))], axis=1))
    rng = np.random.default_rng(52)
    d = ImageDraw.Draw(im)
    for _ in range(26):
        x, y = rng.uniform(90, 370), rng.uniform(84, 106)
        r = rng.uniform(5, 10)
        colour = (64, 132, 46, 255) if rng.random() < .45 else (176, 70, 24, 255) if rng.random() < .5 else (246, 214, 120, 255)
        d.ellipse(s((x - r, y - r * .6, x + r, y + r * .6)), fill=colour)
    shine = mask(size, lambda d: d.arc(s((80, 40, 380, 210)), 30, 70, fill=255, width=7 * SS))
    im.paste(Image.new('RGBA', big, (255, 255, 255, 255)), (0, 0), Image.fromarray(np.asarray(shine) // 4))
    return finish(im, size, pad=8)


def ladle():
    size = (130, 400)
    big = (size[0] * SS, size[1] * SS)
    handle = mask(size, lambda d: (d.rounded_rectangle(s((56, 14, 74, 312)), radius=9 * SS, fill=255),
                                   d.polygon([s(p) for p in ((58, 296), (72, 296), (78, 322), (52, 322))], fill=255)))
    hole = mask(size, lambda d: d.ellipse(s((60, 24, 70, 34)), fill=255))
    bowl = mask(size, lambda d: d.ellipse(s((14, 306, 116, 386)), fill=255))
    inner = mask(size, lambda d: d.ellipse(s((24, 312, 106, 352)), fill=255))
    im = outlined(size, [(handle, gradient(big, STEEL)), (bowl, gradient(big, STEEL))])
    paint(im, inner, gradient(big, [(0., (96, 104, 112)), (.5, (160, 168, 176)), (1., (98, 106, 114))], axis=1))
    im.paste(Image.new('RGBA', big, (0, 0, 0, 0)), (0, 0), hole)
    return finish(im, size)


DRAW = {'prop_mobile_phone': phone, 'prop_steel_glass': glass, 'prop_kadhai': kadhai, 'prop_ladle': ladle}


def register(manifest=ROOT / 'assetRegistry.json'):
    import json
    from cartoon.skeleton.auto_rig import write_json
    data = json.loads(Path(manifest).read_text(encoding='utf-8'))
    ids = [a['id'] for a in data['assets']]
    at = ids.index('prop_mobile_phone') if 'prop_mobile_phone' in ids else len(ids) - 1
    for i, (pid, text) in enumerate(PROPS.items()):
        entry = {'id': pid, 'type': 'prop', 'group': 'general', 'description': text, 'source': 'project',
                 'status': 'approved', 'renderer': 'static', 'file': f'props/general/{pid}.png', 'art_origin': ORIGIN}
        if pid in ids:
            # A master-list entry keeps its id, description and source; only
            # its art and status change.
            old = data['assets'][ids.index(pid)]
            data['assets'][ids.index(pid)] = {**old, 'status': 'approved', 'renderer': 'static',
                                              'file': entry['file'], 'art_origin': ORIGIN}
        else:
            data['assets'].insert(at + i, entry)
            ids = [a['id'] for a in data['assets']]
    write_json(manifest, data)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for pid, fn in DRAW.items():
        im = fn()
        im.save(OUT / f'{pid}.png')
        print(pid, im.size)
    register()


if __name__ == '__main__':
    main()
