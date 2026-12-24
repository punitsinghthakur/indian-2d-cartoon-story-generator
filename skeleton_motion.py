"""V0.5.0 reusable movements for every auto-rigged standardized character.

Movements are written once, as joint angles and body-relative distances, so
any rig produced by auto_rig.py plays them without character code. Timing and
amplitudes are ported from the measured V0.4 rigs:
  talk / gesture / nod   village_rig.arm_pose and body_mesh
  side walk              character_views.side_kinematics, village_turnaround_rigs.kinematics
  front / back walk      character_views.depth_warp / depth_foot_offsets
  speech head motion     view_faces.apply_head

Angles are radians in screen space (y points down): a hanging limb rotated by
a NEGATIVE angle swings toward +x. In the side view +x is forward. A POSITIVE
torso angle leans the trunk forward.

V0.5.1 adds the reusable action library (run, namaste, point, pick, eat, cook,
serve, give) and postures (stand, sit on a seat, sleep on a bed). Hand actions
are upper-body only, so they also play while seated.
"""
import math
from stride_rig import foot_motion, STANCE

V050_ACTIONS = ('idle', 'walk', 'talk', 'gesture', 'nod')
HAND_ACTIONS = ('namaste', 'point', 'eat', 'cook', 'serve', 'give')
ACTIONS = V050_ACTIONS + ('run', 'pick') + HAND_ACTIONS
POSTURES = ('stand', 'sit', 'sleep')
REFERENCE_HEIGHT = 483.          # the turnaround rigs the pixel constants came from
DEPTH_FACTOR = 1.65              # walk_path foreshortening calibration
ARM_SWING = .28                  # walking shoulder swing (rad)
RUN_STANCE = .36                 # running foot contact share: flight between steps
RUN_STRIDE, RUN_LIFT = 1.7, 2.3  # running stride and foot lift, relative to walking
RUN_SWING = .62
FRONT_POINT_RAISE, FRONT_GIVE_RAISE = 1.30, .95   # front arm raise (radians)
FRONT_TUCK = .015                # raised front arm: shoulder slides inward, body heights
SIT_VIEWS = ('side',)             # front-view sitting read as a squat in review: later version
SLEEP_VIEWS = ('side',)


def views_for(action, body_type, views):
    """Views of a rig in which a movement is implemented and QA-checked."""
    if action not in ACTIONS:
        return []
    if action == 'run' and body_type != 'legs':
        return []                # a long garment cannot show a running stride
    if action in ('pick', 'eat'):
        # Bending to the ground, and a hand to the mouth (the forearm would
        # need foreshortening in the front view), read only from the side.
        return [v for v in views if v == 'side']
    if action in HAND_ACTIONS:
        return [v for v in views if v in ('side', 'front')]
    return list(views)


def posture_views(posture, body_type, views):
    if posture == 'sit':
        return [v for v in views if v in SIT_VIEWS]
    if posture == 'sleep':
        return [v for v in views if v in SLEEP_VIEWS]
    return list(views) if posture == 'stand' else []


def posture_allows(posture, action):
    """Hand actions play in any posture; feet actions need standing; a
    sleeping character only breathes."""
    if posture == 'sleep':
        return action == 'idle'
    if posture == 'sit':
        return action not in ('walk', 'run', 'pick')
    return True


def _smooth(x):
    x = max(0., min(1., x))
    return x * x * (3 - 2 * x)


def run_foot(phase, stride, lift):
    """Running foot path: short contact, then a high, fast swing."""
    q = phase % 1
    if q < RUN_STANCE:
        return stride * (.5 - q / RUN_STANCE), 0., True
    v = (q - RUN_STANCE) / (1 - RUN_STANCE)
    return stride * (-.5 + _smooth(v)), -lift * math.sin(math.pi * v), False


def _w(phase, offset=0.):
    return .5 + .5 * math.sin(math.tau * (phase + offset))


def arm_signs(view):
    """Rotation sign that moves each arm outward/forward."""
    if view == 'side':
        return {'near': -1., 'far': -1.}
    return {'right': -1., 'left': 1.}


def lead_side(view):
    return 'near' if view == 'side' else 'right'


def pose(view, body_type, action, phase, amount, dims, head=(0., 0.), posture=('stand', 0.)):
    """Pose deltas for one frame.

    dims: body_height, stride, lift (this view's pixels).
    head: speech head motion (tilt -1..1, nod 0..1) from lipsync.head_motion.
    posture: ('stand', 0) | ('sit', 0..1 sitting down) | ('sleep', 0..1 lying
    down from sitting on the bed edge).
    Returns root offset, torso/head angles, per-arm (shoulder, elbow) angle
    deltas, per-foot ankle offsets with stance flags, leg mode and skirt sway,
    hand IK targets and the posture blend.
    """
    if action not in ACTIONS:
        raise ValueError(f'unknown movement {action!r}')
    kind, settle = posture
    if kind not in POSTURES:
        raise ValueError(f'unknown posture {kind!r}')
    if not posture_allows(kind, action):
        raise ValueError(f'{action} cannot be played in posture {kind}')
    H = dims['body_height']
    k = H / REFERENCE_HEIGHT
    sides = ('near', 'far') if view == 'side' else ('left', 'right')
    sign = arm_signs(view)
    lead = lead_side(view)
    a = max(0., min(1., amount))
    out = {'root': (0., 0.), 'torso': 0., 'head': 0., 'head_dy': 0.,
           'arms': {s: (0., 0.) for s in sides}, 'feet': {s: (0., 0., 0., True) for s in sides},
           'skirt': 0., 'legs': 'ik' if view == 'side' else 'stretch', 'targets': {},
           'sit': 0., 'lie': 0.}
    if kind == 'sit':
        out['sit'] = max(0., min(1., settle))
    elif kind == 'sleep':
        out['sit'], out['lie'] = 1., max(0., min(1., settle))
    # Speech head motion (view_faces.apply_head amplitudes).
    tilt, nod = head
    out['head'] = (.020 if view != 'side' else .012) * tilt + (.026 if view == 'side' else 0.) * nod
    out['head_dy'] = (1.8 if view != 'side' else .6) * nod * k
    if action == 'idle':
        b = math.sin(math.tau * phase)
        out['root'] = (0., -1.1 * k * b)
        out['head'] += .006 * math.sin(math.tau * (phase + .25))
        out['arms'] = {s: (sign[s] * .012 * b, 0.) for s in sides}
    elif action in ('talk', 'gesture'):
        for s in sides:
            w = _w(phase, 0. if s == lead else .5)
            if action == 'talk':
                du, dl = (.045 + .03 * w) * a, (.18 + .18 * w) * a
            else:
                du, dl = (.13 + .10 * w) * a, (.45 + .30 * w) * a
            if s != lead:
                du, dl = (du * .72, dl * .78) if action == 'talk' else (.03 * a, .10 * a)
            out['arms'][s] = (sign[s] * du, sign[s] * dl)
        if not any(head):
            out['head'] += .013 * math.sin(math.tau * phase) * a
    elif action == 'nod':
        out['head'] += .037 * math.sin(math.tau * phase) * a
        out['head_dy'] += 1.2 * k * max(0., math.sin(math.tau * phase)) * a
    elif action == 'walk':
        stride, lift = dims['stride'], dims['lift']
        if view == 'side':
            for i, s in enumerate(('far', 'near')):
                q = (phase + i * .5) % 1
                dx, dy, stance = foot_motion(q, stride, lift)
                # Camera-far foot slightly higher: a projected depth cue.
                out['feet'][s] = (dx * a, dy * a - (2.5 * k * a if s == 'far' else 0.),
                                  0. if stance else -.10 * math.sin(math.tau * q) * a, stance)
                wave = math.cos(math.tau * (q - .04))
                out['arms'][s] = (ARM_SWING * wave * a, (-.06 - .11 * max(0., -wave)) * a)
            if body_type == 'long_garment':
                # Long garments hide knees: gentle rise and fall, slight hem swing.
                out['root'] = (0., -1.2 * k * a * (1 - math.cos(2 * math.tau * phase)) / 2)
                out['skirt'] = .10 * stride * math.sin(math.tau * phase) * a
        else:
            direction = 1. if view == 'front' else -1.
            depth = stride / DEPTH_FACTOR
            for i, s in enumerate(('left', 'right')):
                q = (phase + i * .5) % 1
                dx, dy, stance = foot_motion(q, depth, lift)
                out['feet'][s] = (0., (direction * dx * .5 + dy) * a, 0., stance)
            sway = 2.7 * k * math.sin(math.tau * phase) * a
            bob = (-2.3 + 2.3 * math.cos(2 * math.tau * phase)) * k * a
            out['root'] = (sway, bob)
            c = math.cos(math.tau * phase) * a
            out['arms'] = {'left': (.035 * c, 0.), 'right': (.035 * c, 0.)}
            if body_type == 'long_garment':
                out['skirt'] = .5 * sway
    elif action == 'run':
        _run(view, phase, a, dims, out, k, sign)
    elif action in HAND_ACTIONS or action == 'pick':
        _hands(view, body_type, action, phase, a, out, sides, sign, lead, H)
    if out['sit'] > 0 and action == 'idle' and view == 'side':
        # Seated hands rest on the lap; lying arms rest along the body.
        rest = out['sit'] * (1 - out['lie'])
        out['arms'] = {s: (du + sign[s] * .22 * rest, dl + sign[s] * .55 * rest) for s, (du, dl) in out['arms'].items()}
    return out


def _run(view, phase, a, dims, out, k, sign):
    stride, lift = dims['stride'] * RUN_STRIDE, dims['lift'] * RUN_LIFT
    out['root'] = (0., 3.2 * k * a * math.cos(2 * math.tau * (phase - .18)))
    if view == 'side':
        for i, s in enumerate(('far', 'near')):
            q = (phase + i * .5) % 1
            dx, dy, stance = run_foot(q, stride, lift)
            out['feet'][s] = (dx * a, dy * a - (2.5 * k * a if s == 'far' else 0.),
                              0. if stance else -.22 * math.sin(math.tau * q) * a, stance)
            wave = math.cos(math.tau * (q - .04))
            out['arms'][s] = (RUN_SWING * wave * a, (-1.25 - .30 * max(0., -wave)) * a)
        out['torso'] = .13 * a
        out['head'] -= .08 * a
        return
    direction = 1. if view == 'front' else -1.
    depth = stride / DEPTH_FACTOR
    for i, s in enumerate(('left', 'right')):
        q = (phase + i * .5) % 1
        dx, dy, stance = run_foot(q, depth, lift)
        out['feet'][s] = (0., (direction * dx * .5 + dy) * a, 0., stance)
    out['root'] = (2.0 * k * math.sin(math.tau * phase) * a, out['root'][1])
    c = math.cos(math.tau * phase)
    for s, pump in (('left', c), ('right', -c)):
        out['arms'][s] = (sign[s] * (.16 + .08 * pump) * a, -sign[s] * (.55 + .35 * pump) * a)


def _hands(view, body_type, action, phase, a, out, sides, sign, lead, H):
    """Hand actions. FK arms (angle deltas) or IK targets: a list of
    (anchor, (dx, dy) in body heights, share) summed into one hand point,
    with an IK weight. Anchors: chest, waist, mouth, shoulder (trunk frame)
    and ground (fixed). solve_pose resolves them on the posed body."""
    side = view == 'side'
    other = [s for s in sides if s != lead][0]
    T = out['targets']
    if action == 'namaste':
        # Palms meet in front of the chest, fingers up; a small respectful bow.
        if side:
            T.update({s: ([('chest', (.035, -.005), 1.)], a) for s in sides})
            out['aim'] = {s: (-math.pi / 2 + .30, a) for s in sides}
        else:
            T.update({'left': ([('chest', (-.022, .05), 1.)], a), 'right': ([('chest', (.022, .05), 1.)], a)})
            out['aim'] = {s: (-math.pi / 2, a) for s in sides}
        out['torso'] = .05 * a
        out['head'] += (.07 if side else .03) * a
        out['head_dy'] += (1.0 if side else 2.0) * a * H / REFERENCE_HEIGHT
    elif action == 'point':
        du = 1.42 if side else FRONT_POINT_RAISE
        out['arms'][lead] = (sign[lead] * du * a, sign[lead] * .06 * a)
        out['arms'][other] = (sign[other] * .04 * a, 0.)
        out['torso'] = .02 * a
        if not side:
            out['tuck'] = {lead: FRONT_TUCK * a}
    elif action == 'give':
        # Open hand held out at chest height, elbow slightly bent.
        out['arms'][lead] = (sign[lead] * (1.10 if side else FRONT_GIVE_RAISE) * a, sign[lead] * (.30 if side else .25) * a)
        out['torso'] = .04 * a
        if not side:
            out['tuck'] = {lead: FRONT_TUCK * a}
    elif action == 'serve':
        # Both hands forward at waist height, as if holding a plate; a slow offer.
        push = .5 - .5 * math.cos(math.tau * phase)
        if side:
            for s, depth in ((lead, 1.), (other, .92)):
                out['arms'][s] = (sign[s] * (.92 + .10 * push) * depth * a, sign[s] * (.60 - .08 * push) * a)
        else:
            # Front: both hands in front of the belly, hands level under a plate.
            T.update({'left': ([('waist', (-.05, -.065 - .01 * push), 1.)], a),
                      'right': ([('waist', (.05, -.065 - .01 * push), 1.)], a)})
            out['aim'] = {'left': (0., a), 'right': (math.pi, a)}
        out['torso'] = (.05 + .03 * push) * a if side else 0.
    elif action == 'cook':
        # Stirring circles with the lead hand, the other hand steadies the pot.
        ang = math.tau * phase * 2
        if side:
            out['arms'][lead] = (sign[lead] * (.80 + .07 * math.cos(ang)) * a, sign[lead] * (.70 + .16 * math.sin(ang)) * a)
            out['arms'][other] = (sign[other] * .72 * a, sign[other] * .62 * a)
        else:
            T.update({lead: ([('waist', (.035 + .025 * math.cos(ang), -.075 + .012 * math.sin(ang)), 1.)], a),
                      other: ([('waist', (-.07, -.055), 1.)], a)})
        out['torso'] = .07 * a if side else 0.
    elif action == 'eat':
        # Side view only: hand from the plate to the mouth and back, once per
        # cycle. The plate is measured in arm lengths from the shoulder, so
        # every character reaches it with the elbow a little bent.
        w = _smooth(.5 - .5 * math.cos(math.tau * phase))
        T[lead] = ([('reach', (.55, .62), 1 - w), ('mouth', (-.030, .040), w)], a)
        out['arms'][other] = (sign[other] * .70 * a, sign[other] * .62 * a)
        out['torso'] = .03 * a
        out['eat'] = w
    elif action == 'pick':
        # Side view only: bend at the waist (and knees with legs), hand to the ground.
        T[lead] = ([('ground', (.13, -.035), 1.)], a)
        if body_type == 'legs':
            out['torso'] = .95 * a
            out['root'] = (-.04 * H * a, .09 * H * a)
        else:
            out['torso'] = .62 * a
        out['head'] -= .25 * a
        out['arms'][other] = (sign[other] * .25 * a, sign[other] * .20 * a)


def cycle_ratio(stride, body_height):
    """Body heights travelled per full walk cycle (feet stay planted)."""
    return stride / body_height / STANCE


def walk_phase(distance_heights, stride, body_height):
    return (distance_heights / cycle_ratio(stride, body_height)) % 1.


def run_phase(distance_heights, stride, body_height):
    """Running cycle from distance travelled: planted feet do not slide."""
    return (distance_heights / (stride * RUN_STRIDE / body_height / RUN_STANCE)) % 1.
