"""V0.5.2: estimate, check and approve how a prop sits in the hand.

No code per prop. The grip data goes to assets/props/grips.json:

  python tools/grip_prop.py estimate prop_steel_glass --grip wrap --uses drink
      finds the grip point from the picture, poses every approved standard
      character holding it (and using it), checks that the prop stays in
      sight and in the hand, and writes a draft record and a review picture
      output/prop-grips/prop_steel_glass.png
  python tools/grip_prop.py approve prop_steel_glass --reviewed
      after looking at the picture: re-checks the art and approves the grip
  python tools/grip_prop.py check [prop ...]
      the pose QA of approved grips again, e.g. after a new character

Grips: wrap (fingers round it), support (palm under it), handle (hangs from
the fist). Uses: drink, phone, stir, eat_from, serve, carry.
Options: --at (wrap: grip height as a share from the top), --held-height
(share of the body height), --upright / --turns, --axis (radians).
"""
import argparse, math, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageDraw
from cartoon.skeleton import prop_grip
from cartoon.skeleton import skeleton_rig as sk

REVIEW_DIR = ROOT / 'output' / 'prop-grips'


def check(prop_id):
    """Pose QA of a prop in every approved standard character's hands."""
    prop_grip.REVIEWING.add(prop_id)
    sk.clear_caches()
    problems, shots, n = [], [], 0
    for name in sorted(sk.load_approved()):
        qa, sh = sk.qa_props(name, [prop_id])
        n += qa['poses']
        problems += qa['problems']
        shots += sh
    return {'poses': n, 'problems': problems}, shots


def review(prop_id, shots, path, height=260):
    tiles = []
    for name, view, act, ph, hold, posture, seat in shots:
        im = sk.sprite(name, view, height, 'right', act, ph, sk.AMOUNTS, (0, 0), 'mouth_rest', None, posture, seat, hold)[0]
        t = Image.new('RGB', (im.width, im.height + 18), (235, 225, 205))
        t.paste(im, (0, 18), im)
        label = f'{name[9:]} {view} {act}{" seated" if seat else ""} {hold[0][1]}'
        ImageDraw.Draw(t).text((3, 3), label, fill=(0, 0, 0))
        tiles.append(t)
    per_row = 8
    rows = [tiles[i:i + per_row] for i in range(0, len(tiles), per_row)]
    W = max(sum(t.width for t in r) for r in rows)
    H = sum(max(t.height for t in r) for r in rows)
    out = Image.new('RGB', (W, H), (235, 225, 205))
    y = 0
    for r in rows:
        x = 0
        for t in r:
            out.paste(t, (x, y))
            x += t.width
        y += max(t.height for t in r)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
    return path


def estimate(prop_id, grip, uses=(), at=None, held_height=None, upright=None, axis=None):
    data = prop_grip.read()
    known = data['props'].get(prop_id)
    if known and known.get('status') == 'approved' and known.get('sha256') == prop_grip.sha(prop_id):
        raise ValueError(f'{prop_id} already has an approved grip for this picture')
    record = prop_grip.estimate(prop_id, grip, uses, at, held_height, upright, axis)
    data['props'][prop_id] = record
    prop_grip.write(data)
    qa, shots = check(prop_id)
    data['props'][prop_id]['qa'] = qa
    prop_grip.write(data)
    path = review(prop_id, shots, REVIEW_DIR / f'{prop_id}.png')
    return record, qa, path


def recheck(prop_ids=()):
    """QA of approved grips again (after a character was added or re-rigged)."""
    data = prop_grip.read()
    ids = list(prop_ids) or sorted(k for k, r in data['props'].items() if r.get('status') == 'approved')
    out = {}
    for pid in ids:
        if prop_grip.approved(pid) is None:
            raise ValueError(f'{pid}: no approved grip for its current picture')
        qa, shots = check(pid)
        data['props'][pid]['qa'] = qa
        review(pid, shots, REVIEW_DIR / f'{pid}.png')
        out[pid] = qa
    prop_grip.write(data)
    return out


def approve(prop_id, reviewed=False):
    if not reviewed:
        raise ValueError('Look at the review picture first, then pass --reviewed')
    data = prop_grip.read()
    r = data['props'].get(prop_id)
    if not r or r.get('status') != 'draft':
        raise ValueError(f'Run: python tools/grip_prop.py estimate {prop_id} ...')
    if r['sha256'] != prop_grip.sha(prop_id):
        raise ValueError('The picture changed after the review; estimate again')
    if r.get('qa', {}).get('problems'):
        raise ValueError('Grip QA did not pass: ' + '; '.join(r['qa']['problems']))
    r['status'] = 'approved'
    prop_grip.write(data)
    prop_grip.REVIEWING.discard(prop_id)
    return r


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    e = sub.add_parser('estimate')
    e.add_argument('prop')
    e.add_argument('--grip', required=True, choices=prop_grip.GRIP_TYPES)
    e.add_argument('--uses', default='')
    e.add_argument('--at', type=float)
    e.add_argument('--held-height', type=float)
    g = e.add_mutually_exclusive_group()
    g.add_argument('--upright', action='store_true', default=None)
    g.add_argument('--turns', dest='upright', action='store_false')
    e.add_argument('--axis', type=float)
    a = sub.add_parser('approve')
    a.add_argument('prop')
    a.add_argument('--reviewed', action='store_true')
    c = sub.add_parser('check')
    c.add_argument('props', nargs='*')
    args = ap.parse_args(argv)
    try:
        if args.cmd == 'estimate':
            uses = tuple(u for u in args.uses.split(',') if u)
            r, qa, path = estimate(args.prop, args.grip, uses, args.at, args.held_height, args.upright, args.axis)
            print(f'{args.prop}: {r["grip"]} grip at {r["point"]}, {r["held_height"]} of body height, '
                  f'{"upright" if r["upright"] else "turns with the hand"}, uses {r["uses"] or "-"}')
            print(f'  pose QA: {qa["poses"]} poses')
            for p in qa['problems']:
                print('  PROBLEM', p)
            print(f'Look at {path}')
        elif args.cmd == 'check':
            bad = 0
            for pid, qa in recheck(args.props).items():
                print(f'{pid}: {qa["poses"]} poses, {len(qa["problems"])} problems')
                for p in qa['problems']:
                    print('  PROBLEM', p)
                bad += len(qa['problems'])
            return 1 if bad else 0
        else:
            approve(args.prop, args.reviewed)
            print(f'Approved grip for {args.prop}')
    except (ValueError, KeyError) as exc:
        print('ERROR:', exc)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
