"""Opt-in facial acting on a standard rig's original painted layers."""
from math import floor

import numpy as np
from PIL import Image


# Inner brow, outer brow, eyelid opening and resting mouth. Distances
# are fractions of the height of the painted blink patch.
POSES = {
    'neutral':   (0., 0., 1., 'mouth_closed'),
    'happy':     (-.12, -.05, .80, 'mouth_rest'),
    'angry':     (.25, -.14, .75, 'mouth_scared'),
    'sad':       (-.20, .23, .87, 'mouth_scared'),
    'scared':    (0., 0., 1., 'mouth_scared'),
    'surprised': (-.15, -.10, 1., 'mouth_round'),
}


def eye_boxes(layer):
    """Split the closed-lid overlay at transparent columns, ignoring dust."""
    mask = np.asarray(layer.getchannel('A')) > 96
    edges = np.flatnonzero(np.diff(np.r_[False, mask.any(axis=0), False]))
    boxes = []
    for left, right in edges.reshape(-1, 2):
        rows = np.flatnonzero(mask[:, left:right].any(axis=1))
        if right-left >= 5 and len(rows) >= 5:
            boxes.append(tuple(map(int, (left, rows[0], right, rows[-1]+1))))
    return boxes


def compatible(parts, view):
    return (all(k in parts for k in ('eyes_closed', 'eyes_half', 'eyes_scared',
                                     'mouth_round', 'mouth_scared', 'mouth_closed', 'mouth_rest'))
            and len(eye_boxes(parts['eyes_closed'])) == (2 if view == 'front' else 1))


def gaze(ident, t):
    """Small coordinated saccades, held between targets. No mutable RNG."""
    seed = sum((i+1)*ord(c) for i, c in enumerate(ident))
    targets = (0, 2, 0, -2, -1, 1, 0, -1)
    phase = (t + seed % 19 * .07) / (1.1 + seed % 5 * .11)
    i = floor(phase)
    a = targets[(i+seed-1) % len(targets)]
    b = targets[(i+seed) % len(targets)]
    return round(a + (b-a)*min(1., (phase-i)*10))


def state(actor, scene, t, ident, expression, lid, cue_time):
    """Quantized transition key for the shared head and pose caches."""
    for line in scene.get('_speech_activity', ()):
        if (line['character'] == ident and 'emotion' in line and not actor.get('_authored_face')
                and line['start'] <= t < line['end']):
            # Use actual audio times after pacing. Ease into the spoken
            # expression and back to the underlying beat before the next line.
            edge = min(.14, (line['end']-line['start'])/3)
            u = min(1., (t-line['start'])/edge, (line['end']-t)/edge)
            return lid, expression, line['emotion'], round(6*u*u*(3-2*u)), gaze(ident, t)
    default = actor.get('expression', 'neutral')
    previous = source = default
    start = None
    if '_walk_state' not in actor:
        for beat in actor.get('beats', []):
            at = cue_time(beat['at'], scene)
            if at > t:
                break
            current = beat.get('expression', default)
            if at > 0 and current != previous:
                start, source = at, previous
            previous = current
    if start is None or t-start >= .24:
        return lid, expression, expression, 6, gaze(ident, t)
    u = (t-start)/.24
    return lid, source, expression, round(6*u*u*(3-2*u)), gaze(ident, t)


def _pose_eye(im, box, direction, pose, shift):
    """Resample only the brow and eye interior with tapered displacements.

    Positive direction points toward the nose. Keeping the displacement
    zero at the rim preserves glasses, hair and the outline of the head.
    """
    inner, outer, opening, _ = pose
    if not shift and opening == 1 and not (inner or outer):
        return
    left, top, right, bottom = box
    h = bottom-top
    w = right-left
    x0, y0 = max(0, left-w//3), max(0, top-h-4)
    x1, y1 = min(im.width, right+w//3), min(im.height, bottom+2)
    patch = np.asarray(im.crop((x0, y0, x1, y1)))
    y, x = np.indices(patch.shape[:2], dtype=float)
    u = (x+x0-(left+right-1)/2)/w
    v = (y+y0-top)/h
    brow = np.clip(1.65-abs(v+.50)*3, 0, 1)*np.clip(2.3-3.6*abs(u), 0, 1)
    brow *= np.clip((.56-u*direction)*6, 0, 1)
    tilt = outer+(inner-outer)*np.clip(.5+u*direction, 0, 1)
    eye = np.clip(1.6-5*(u*u+(v-.52)**2), 0, 1)
    sx = x - shift*.059*w*eye
    sy = y - tilt*h*brow + (1/opening-1)*(v-.52)*h*eye
    # Bilinear sampling keeps subpixel gaze changes visible on small rigs.
    sx = sx.clip(0, patch.shape[1]-1.001)
    sy = sy.clip(0, patch.shape[0]-1.001)
    i, j = sx.astype(int), sy.astype(int)
    fx, fy = (sx-i)[..., None], (sy-j)[..., None]
    row0 = patch[j, i]*(1-fx) + patch[j, i+1]*fx
    row1 = patch[j+1, i]*(1-fx) + patch[j+1, i+1]*fx
    im.paste(Image.fromarray(np.rint(row0*(1-fy)+row1*fy).astype('uint8')), (x0, y0))


def painted_frown(parts, source, view, mouth):
    """Use registered lips only on a matching, unscaled cut of the source head."""
    from cartoon.skeleton.standard_character import SPEECH_SHAPES
    from cartoon.views import character_views, view_faces
    if not isinstance(source, str) or source not in view_faces.FACES.get(view, {}):
        return parts[mouth]
    box = view_faces.FACES[view][source]['box']
    try:
        original = character_views.source(source, view)
    except (OSError, ValueError, KeyError):
        # Portable rigs can be installed without the original turnaround.
        return parts[mouth]
    if original.size != parts['head'].size:
        return parts[mouth]
    src = np.asarray(original.crop(box))
    head = np.asarray(parts['head'].crop(box))[:, :, 3] > 0
    rest = np.asarray(parts['mouth_rest'].crop(box))
    if not head.any() or not np.array_equal(rest[head], src[head]):
        return parts[mouth]
    # As in convert_to_standard.clip_to_head, keep the moving jaw but
    # exclude unchanged collar and neck pixels outside the head.
    patch = np.array(view_faces.face_patch(source, view, *SPEECH_SHAPES[mouth], scared=1))
    unchanged = np.abs(patch.astype(int)-src).max(axis=2) <= 2
    patch[unchanged & ~head] = 0
    layer = Image.new('RGBA', original.size)
    layer.paste(Image.fromarray(patch), box[:2])
    return layer


def compose(base, parts, mouth, key, frown):
    """Keep the phoneme constant while blending the lip corners and eyes."""
    lid, source, target, step, shift = key
    boxes = eye_boxes(parts['eyes_closed'])

    def paint(expression):
        pose = POSES[expression]
        im = base.copy()
        if mouth == 'mouth_rest':
            layer = parts[pose[3]]
        elif expression in ('sad', 'scared', 'angry'):
            layer = frown()
        else:
            layer = parts[mouth]
        im.alpha_composite(layer)
        if expression in ('scared', 'surprised'):
            wide = parts['eyes_scared']
            if lid:
                # Only keep the brows. The wide sclera extends beyond the
                # ordinary lid mask and would leave a ring around the blink.
                top = min(box[1] for box in boxes)
                wide = wide.crop((0, 0, wide.width, top))
            im.alpha_composite(wide)
        for index, box in enumerate(boxes):
            _pose_eye(im, box, 1 if index == 0 else -1, pose, shift if not lid else 0)
        if lid:
            im.alpha_composite(parts[lid])
        return im

    if step == 6:
        return paint(target)
    return Image.blend(paint(source), paint(target), step/6)
