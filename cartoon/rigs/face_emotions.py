"""V0.5.9: the full set of emotions for painted village and legacy faces.

Angry, sad and surprised (plus happy and scared where a face had none) and a
small horizontal gaze reuse the standard rig's brow and eye warp
(cartoon.skeleton.facial._pose_eye): brows bend and the eye opening and
pupils move, and the displacement tapers to zero at the rim, so hair,
glasses, moustaches and the outline of the head stay untouched. Expressions
that a face already had keep their original drawing.
"""
import numpy as np
from PIL import Image

from cartoon.rigs.rigging import mark_connected
from cartoon.skeleton.facial import _pose_eye

# Inner brow, outer brow, eye opening (fractions of the eye height).
POSES = {
    'neutral':   (0., 0., 1.),
    'happy':     (-.12, -.05, .86),
    'angry':     (.28, -.14, .78),
    'sad':       (-.22, .22, .88),
    'scared':    (-.28, -.06, 1.06),
    'surprised': (-.24, -.20, 1.08),
}
FULL = frozenset(POSES)


def split(expression):
    """An expression is a name or (name, gaze). Gaze is in eye-warp units."""
    if isinstance(expression, tuple):
        return expression[0], expression[1]
    return expression, 0


def with_gaze(expression, shift):
    return (expression, shift) if shift else expression


def _skin(a, x, y):
    """Median colour of opaque skin-toned pixels around (x, y)."""
    h, w = a.shape[:2]
    patch = a[max(0, y-3):min(h, y+4), max(0, x-3):min(w, x+4)].reshape(-1, 4)
    patch = patch[patch[:, 3] > 200]
    return np.median(patch[:, :3], axis=0) if len(patch) else None


def eye_box(img, center, spacing):
    """Bounding box of the painted eye (outline, sclera and pupil) at center.

    The eye is the connected component of non-skin pixels at its centre.
    A component that runs into glasses or hair falls back to a box of the
    usual proportions of this art.
    """
    a = np.asarray(img)
    cx, cy = (round(v) for v in center)
    # Registered points mark the eye only roughly: find the nearest sclera.
    radius = max(6, round(spacing*.55))
    x0, y0 = max(0, cx-radius), max(0, cy-radius)
    x1, y1 = min(a.shape[1], cx+radius+1), min(a.shape[0], cy+radius+1)
    win = a[y0:y1, x0:x1].astype(int)
    white = (win[..., :3].min(axis=2) > 205) & (win[..., 3] > 200)
    ys, xs = np.nonzero(white)
    if len(ys):
        d = (xs+x0-cx)**2+(ys+y0-cy)**2
        k = int(np.argmin(d))
        if d[k] <= (spacing*.5)**2:
            cx, cy = int(xs[k]+x0), int(ys[k]+y0)
    radius = max(6, round(spacing*.45))
    skin = _skin(a, cx, cy+round(spacing*.42))
    x0, y0 = max(0, cx-radius), max(0, cy-radius)
    x1, y1 = min(a.shape[1], cx+radius+1), min(a.shape[0], cy+radius+1)
    default_w, default_h = spacing*.46, spacing*.50
    default = (round(cx-default_w/2), round(cy-default_h/2), round(cx+default_w/2), round(cy+default_h/2))
    if skin is None:
        return default
    win = a[y0:y1, x0:x1].astype(int)
    other = (np.abs(win[..., :3]-skin).max(axis=2) > 48) & (win[..., 3] > 160)
    mask = Image.fromarray(np.uint8(other)*255, 'L')
    if not mark_connected(mask, (cx-x0, cy-y0)):
        return default
    comp = np.asarray(mask) == 128
    rows, cols = np.flatnonzero(comp.any(axis=1)), np.flatnonzero(comp.any(axis=0))
    box = (int(cols[0])+x0, int(rows[0])+y0, int(cols[-1])+x0+1, int(rows[-1])+y0+1)
    w, h = box[2]-box[0], box[3]-box[1]
    # Hair, glasses or a brow touching the eye make the component too big.
    if not (spacing*.22 <= w <= spacing*.70 and spacing*.22 <= h <= spacing*.75):
        return default
    return box


def _ring(a, skin, box, row):
    """True when the dark line at `row` above the eye runs down beside the
    eye, as the rim of glasses does. A brow stays above the eye."""
    left, top, right, bottom = box
    w, h = right-left, bottom-top
    x0, x1 = max(0, left-w), min(a.shape[1], right+w)
    y1 = min(a.shape[0], bottom+h//2)
    win = a[row:y1, x0:x1].astype(int)
    dark = (np.abs(win[..., :3]-skin).max(axis=2) > 48) & (win[..., 3] > 160)
    # Leave the eye itself out, so only a line around it can connect.
    dark[max(0, top-row):bottom-row, left-x0:right-x0] = False
    mask = Image.fromarray(np.uint8(dark)*255, 'L')
    cols = np.flatnonzero(dark[0])
    if not len(cols):
        return False
    middle = cols[np.argmin(np.abs(cols-((left+right)//2-x0)))]
    mark_connected(mask, (int(middle), 0))
    reach = np.flatnonzero((np.asarray(mask) == 128).any(axis=1))
    return bool(len(reach)) and row+reach[-1] >= top+h*.6


def brow_band(img, box):
    """Vertical centre and half-height of the brow above an eye box, in eye
    heights from the box top (negative is up). Thin rings such as glasses
    and the eye's own outline are skipped; hair far above is not reached."""
    a = np.asarray(img).astype(int)
    left, top, right, bottom = box
    w, h = right-left, bottom-top
    skin = _skin(a, (left+right)//2, min(a.shape[0]-1, bottom+round(h*.35)))
    if skin is None:
        return -.5, .3
    y0 = max(0, top-round(2.3*h))
    # Only above the eye itself: hair at the side of the face is not a brow.
    x0, x1 = left+round(w*.15), right-round(w*.15)
    win = a[y0:top, x0:x1]
    luma = win[..., :3] @ (.3, .59, .11)
    dark = ((np.abs(win[..., :3]-skin).max(axis=2) > 48) & (win[..., 3] > 160)
            & (luma < float(np.dot(skin, (.3, .59, .11)))-25))
    rows = dark.sum(axis=1) >= max(2, .4*(x1-x0))
    bands, start = [], None
    for y, on in enumerate(np.r_[rows, False]):
        if on and start is None:
            start = y
        elif not on and start is not None:
            bands.append((start, y))
            start = None
    for s, e in reversed(bands):            # nearest to the eye first
        if e-s >= 2 and (top-y0)-e >= max(2, .12*h) and not _ring(a, skin, box, y0+(s+e)//2):
            # A brow that runs into the hair: keep its lower edge.
            s = max(s, e-round(.6*h))
            centre = (y0+(s+e)/2-top)/h
            return centre, max(.22, (e-s)/h*.75)
    return -.5, .3


def pose_eye(im, box, direction, pose, shift, band):
    """Like the standard rig's warp, but bends only the measured brow band and
    never pulls the eye outline upward."""
    inner, outer, opening = pose
    left, top, right, bottom = box
    w, h = right-left, bottom-top
    centre, half = band
    reach = half*1.35
    x0, y0 = max(0, left-w//2), max(0, top+int(np.floor((centre-reach)*h))-3)
    x1, y1 = min(im.width, right+w//2), min(im.height, bottom+2)
    patch = np.asarray(im.crop((x0, y0, x1, y1))).astype(float)
    y, x = np.indices(patch.shape[:2], dtype=float)
    u = (x+x0-(left+right-1)/2)/w
    v = (y+y0-top)/h
    brow = np.clip((1-np.abs(v-centre)/reach)*2.4, 0, 1)*np.clip(2.4-3.4*abs(u), 0, 1)
    brow *= np.clip((-v-.06)*9, 0, 1)
    brow *= np.clip((.62-u*direction)*6, 0, 1)
    tilt = outer+(inner-outer)*np.clip(.5+u*direction, 0, 1)
    eye = np.clip(1.6-5*(u*u+(v-.52)**2), 0, 1)
    sx = x - shift*.059*w*eye
    sy = y - tilt*h*brow + (1/opening-1)*(v-.52)*h*eye
    sx = sx.clip(0, patch.shape[1]-1.001)
    sy = sy.clip(0, patch.shape[0]-1.001)
    i, j = sx.astype(int), sy.astype(int)
    fx, fy = (sx-i)[..., None], (sy-j)[..., None]
    row0 = patch[j, i]*(1-fx) + patch[j, i+1]*fx
    row1 = patch[j+1, i]*(1-fx) + patch[j+1, i+1]*fx
    im.paste(Image.fromarray(np.rint(row0*(1-fy)+row1*fy).astype('uint8')), (x0, y0))


def round_mouth(im, x, y, w, h, scale=4):
    """Anti-aliased small open mouth (surprise) centred at x, y."""
    rx, ry = min(5.5, max(3., w*.28)), min(7., max(4., h*.75+2))
    size = (round(rx*2+6)*scale, round(ry*2+6)*scale)
    layer = Image.new('RGBA', size)
    from PIL import ImageDraw
    d = ImageDraw.Draw(layer)
    cx, cy = size[0]/2, size[1]/2
    d.ellipse((cx-rx*scale, cy-ry*scale, cx+rx*scale, cy+ry*scale), fill=(58, 22, 18, 255))
    d.ellipse((cx-(rx-1.1)*scale, cy-(ry-1.1)*scale, cx+(rx-1.1)*scale, cy+(ry-1.1)*scale), fill=(88, 34, 30, 255))
    d.ellipse((cx-rx*.55*scale, cy+ry*.2*scale, cx+rx*.55*scale, cy+(ry-1.2)*scale), fill=(200, 96, 86, 255))
    layer = layer.resize((size[0]//scale, size[1]//scale), Image.Resampling.LANCZOS)
    out = im.copy()
    out.alpha_composite(layer, (round(x-layer.width/2), round(y-layer.height/2)))
    return out


def boxes(img, eyes, spacing=None):
    eyes = sorted(eyes)
    if spacing is None:
        spacing = abs(eyes[-1][0]-eyes[0][0]) if len(eyes) > 1 else 30
    return [eye_box(img, tuple(e), float(spacing)) for e in eyes]


_BOXES = {}


def emote(img, eyes, expression, shift=0, spacing=None, nose=1, key=None):
    """Return a copy of img with the brows, lids and pupils posed.

    eyes are the painted eye centres. With one eye (a profile), nose says on
    which side of it the nose is: 1 to the right, -1 to the left. key names
    the unposed artwork, so its eye boxes are measured once.
    """
    pose = POSES[expression]
    if pose == POSES['neutral'] and not shift:
        return img
    im = img.copy()
    if key is None or key not in _BOXES:
        found = boxes(img, eyes, spacing)
        found = [(box, brow_band(img, box)) for box in found]
        if key is not None:
            _BOXES[key] = found
    else:
        found = _BOXES[key]
    for i, (box, band) in enumerate(found):
        direction = nose if len(found) == 1 else (1 if i == 0 else -1)
        pose_eye(im, box, direction, pose, shift, band)
    return im
