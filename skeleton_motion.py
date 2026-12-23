"""V0.5.0 reusable movements for every auto-rigged standardized character.

Movements are written once, as joint angles and body-relative distances, so
any rig produced by auto_rig.py plays them without character code. Timing and
amplitudes are ported from the measured V0.4 rigs:
  talk / gesture / nod   village_rig.arm_pose and body_mesh
  side walk              character_views.side_kinematics, village_turnaround_rigs.kinematics
  front / back walk      character_views.depth_warp / depth_foot_offsets
  speech head motion     view_faces.apply_head

Angles are radians in screen space (y points down): a hanging limb rotated by
a NEGATIVE angle swings toward +x. In the side view +x is forward.
"""
import math
from stride_rig import foot_motion, STANCE

ACTIONS = ('idle', 'walk', 'talk', 'gesture', 'nod')
REFERENCE_HEIGHT = 483.          # the turnaround rigs the pixel constants came from
DEPTH_FACTOR = 1.65              # walk_path foreshortening calibration
ARM_SWING = .28                  # walking shoulder swing (rad)


def _w(phase, offset=0.):
    return .5 + .5 * math.sin(math.tau * (phase + offset))


def arm_signs(view):
    """Rotation sign that moves each arm outward/forward."""
    if view == 'side':
        return {'near': -1., 'far': -1.}
    return {'right': -1., 'left': 1.}


def lead_side(view):
    return 'near' if view == 'side' else 'right'


def pose(view, body_type, action, phase, amount, dims, head=(0., 0.)):
    """Pose deltas for one frame.

    dims: body_height, stride, lift (this view's pixels).
    head: speech head motion (tilt -1..1, nod 0..1) from lipsync.head_motion.
    Returns root offset, torso/head angles, per-arm (shoulder, elbow) angle
    deltas, per-foot ankle offsets with stance flags, leg mode and skirt sway.
    """
    if action not in ACTIONS:
        raise ValueError(f'unknown movement {action!r}')
    H = dims['body_height']
    k = H / REFERENCE_HEIGHT
    sides = ('near', 'far') if view == 'side' else ('left', 'right')
    sign = arm_signs(view)
    lead = lead_side(view)
    a = max(0., min(1., amount))
    out = {'root': (0., 0.), 'torso': 0., 'head': 0., 'head_dy': 0.,
           'arms': {s: (0., 0.) for s in sides}, 'feet': {s: (0., 0., 0., True) for s in sides},
           'skirt': 0., 'legs': 'ik' if view == 'side' else 'stretch'}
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
    return out


def cycle_ratio(stride, body_height):
    """Body heights travelled per full walk cycle (feet stay planted)."""
    return stride / body_height / STANCE


def walk_phase(distance_heights, stride, body_height):
    return (distance_heights / cycle_ratio(stride, body_height)) % 1.
