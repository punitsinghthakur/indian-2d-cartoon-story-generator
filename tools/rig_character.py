"""V0.5.0: rig, check and approve a standardized layered character.

The character folder assets/rig_characters/<id>/ follows
docs/STANDARD_CHARACTER_FORMAT.md. No code is written per character:

  python tools/rig_character.py rig char_new_name
      infers the skeleton (auto_rig), runs pose QA on every view and movement,
      writes rig.json (draft), review-skeleton.png and review-poses.png
  python tools/rig_character.py approve char_new_name --reviewed
      after looking at both review pictures: re-checks the art, approves the
      rig, writes preview.png and actor-example.json and registers the
      character (renderer skeleton_rig) in assetRegistry.json
"""
import argparse, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from PIL import Image
from cartoon.skeleton import auto_rig
from cartoon.skeleton import skeleton_rig as sk
from cartoon.skeleton import standard_character as sc

DEFAULT_MANIFEST = ROOT / 'assetRegistry.json'
DEFAULT_CHANNEL = ROOT / 'channel.config.json'
REVIEW_POSES = [('idle', 0), ('walk', 0), ('walk', 12), ('walk', 24), ('walk', 36), ('talk', 18), ('gesture', 6), ('nod', 12)]
# V0.5.1 action library: one telling frame per movement, shown where the view supports it.
REVIEW_ACTIONS = [('run', 6), ('run', 30), ('namaste', 0), ('point', 0), ('give', 0), ('serve', 0),
                  ('cook', 0), ('eat', 24), ('pick', 0)]


def folder(name, assets=sk.ASSETS):
    if not sc.ID.fullmatch(str(name)):
        raise ValueError('Use an id like char_new_name')
    return Path(assets) / sc.FOLDER / name


def review_poses(name, path, height=300):
    """One row per view of the reusable movements, for the human review."""
    rig = sk.rig_of(name)
    caps = rig['capabilities']
    rows = []
    for view in rig['views']:
        mouth = 'mouth_rest' if rig['views'][view]['face'] else None
        tiles = [sk.sprite(name, view, height, 'right', a, ph, sk.AMOUNTS, (0, 0), mouth)[0] for a, ph in REVIEW_POSES]
        tiles += [sk.sprite(name, view, height, 'right', a, ph, sk.AMOUNTS, (0, 0), mouth)[0]
                  for a, ph in REVIEW_ACTIONS if view in caps.get('action_views', {}).get(a, ())]
        H = rig['views'][view]['body_height']
        seats = [('sit', st) for st in sk.QA_SEATS.values()] + [('sleep', sk.QA_BED)]
        for kind, st in seats:
            if view in caps.get('postures', {}).get(kind, ()):
                seat = tuple(c * H for c in st[:3]) + (st[3],)
                eyes = sk.eyes_for(rig, view, 3, False) if kind == 'sleep' else None
                tiles.append(sk.sprite(name, view, height, 'right', 'idle', 0, 0, (0, 0), mouth, eyes,
                                       (kind, sk.SETTLE_STEPS), seat)[0])
        row = Image.new('RGB', (sum(t.width for t in tiles), max(t.height for t in tiles)), (150, 170, 190))
        x = 0
        for t in tiles:
            row.paste(t, (x, 0), t)
            x += t.width
        rows.append(row)
    out = Image.new('RGB', (max(r.width for r in rows), sum(r.height for r in rows)), (150, 170, 190))
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.height
    out.save(path)
    return path


def rig(name, assets=sk.ASSETS):
    """Draft rig plus QA; returns (rig, qa). Raises auto_rig.RigError."""
    d = folder(name, assets)
    r = auto_rig.build(d)
    auto_rig.write_json(d / 'rig.json', r)
    auto_rig.review_image(d, r)
    sk.install(r, d)
    try:
        qa = sk.qa_sweep(name)
        review_poses(name, d / 'review-poses.png')
    finally:
        sk.uninstall(name)
    auto_rig.write_json(d / 'qa-report.json', {'rig_sha256': sk.rig_sha(d), **qa})
    return r, qa


def preview(name, path):
    rig = sk.rig_of(name)
    view = 'front' if 'front' in rig['views'] else 'side'
    im = sk.sprite(name, view, 400, 'right', 'idle', 0, 0, (0, 0), 'mouth_rest' if rig['views'][view]['face'] else None)[0]
    im.crop(im.getchannel('A').getbbox()).save(path)
    # A transparent border keeps the cutout check (alpha must reach 0).
    with Image.open(path) as p:
        out = Image.new('RGBA', (p.width + 8, p.height + 8))
        out.alpha_composite(p.convert('RGBA'), (4, 4))
    out.save(path)
    return path


def approve(name, reviewed=False, manifest=DEFAULT_MANIFEST, assets=sk.ASSETS, channel=DEFAULT_CHANNEL):
    if not reviewed:
        raise ValueError('Look at review-skeleton.png and review-poses.png first, then pass --reviewed')
    d = folder(name, assets)
    if not (d / 'rig.json').is_file() or not (d / 'review-poses.png').is_file():
        raise ValueError(f'Run: python tools/rig_character.py rig {name}')
    draft = sk.read_rig(d)
    if draft.get('status') != 'draft':
        raise ValueError(f'{name} is already approved; keep it and use a new id for new art')
    fresh = auto_rig.build(d)
    if fresh != draft:
        raise ValueError('The art changed after the reviewed rig was made; run rig again and review the new pictures')
    report = json.loads((d / 'qa-report.json').read_text(encoding='utf-8'))
    if report.get('rig_sha256') != sk.rig_sha(d) or report.get('problems'):
        raise ValueError('Pose QA did not pass for this rig: ' + '; '.join(report.get('problems') or ['run rig again']))
    data = json.loads(Path(manifest).read_text(encoding='utf-8'))
    # A rig made again with a newer generator (same art) replaces its own
    # registry entry; any other asset with this id is never overwritten.
    known = [i for i, a in enumerate(data['assets']) if a['id'] == name]
    if known and data['assets'][known[0]].get('renderer') != 'skeleton_rig':
        raise ValueError(f'{name} is already a registered asset')
    approved = {**draft, 'status': 'approved', 'qa': {k: v for k, v in report.items() if k != 'rig_sha256'}}
    # Every speaking character keeps its voice in the channel settings, like
    # the hand-made cast; an existing choice there is never overwritten.
    channel_data = json.loads(Path(channel).read_text(encoding='utf-8'))
    voices = channel_data.setdefault('settings', {}).setdefault('characterVoices', {})
    voices.setdefault(name, draft.get('voice_style', 'samanya'))
    rig_path = d / 'rig.json'
    original = rig_path.read_bytes()
    original_manifest = Path(manifest).read_bytes()
    preview_path = d / 'preview.png'
    original_preview = preview_path.read_bytes() if preview_path.is_file() else None
    staged = Path(str(manifest) + '.skeleton-rig.tmp')
    staged_channel = Path(str(channel) + '.skeleton-rig.tmp')
    try:
        auto_rig.write_json(rig_path, approved)
        sk.install(approved, d)
        preview(name, d / 'preview.png')
        manifest_data = sc.read_manifest(d)
        entry = {'id': name, 'type': 'character', 'group': 'standard',
                 'description': manifest_data.get('description') or name, 'source': 'project',
                 'status': 'approved', 'renderer': 'skeleton_rig', 'file': f'{sc.FOLDER}/{name}/preview.png',
                 'rig_profile': auto_rig.GENERATOR, 'rig_sha256': sk.rig_sha(d),
                 'actions': approved['capabilities']['actions'], 'expressions': approved['capabilities']['expressions'],
                 'gender': approved['gender'], 'character_views': approved['capabilities']['views']}
        if 'voice_style' in approved:
            entry['voice_style'] = approved['voice_style']
        if 'source' in manifest_data:
            entry['art_origin'] = manifest_data['source'].get('method', '')
        if known:
            data['assets'][known[0]] = entry
        else:
            data['assets'].append(entry)
        auto_rig.write_json(staged, data)
        from cartoon.catalog.asset_registry import AssetRegistry
        AssetRegistry(staged, assets)
        auto_rig.write_json(staged_channel, channel_data)
        staged.replace(manifest)
        staged_channel.replace(channel)
    except Exception:
        rig_path.write_bytes(original)
        Path(manifest).write_bytes(original_manifest)
        staged.unlink(missing_ok=True)
        staged_channel.unlink(missing_ok=True)
        if original_preview is None:
            preview_path.unlink(missing_ok=True)
        else:
            preview_path.write_bytes(original_preview)
        sk.uninstall(name)
        raise
    view = 'side'
    auto_rig.write_json(d / 'actor-example.json', {
        'asset': name, 'id': 'patra', 'character_view': view, 'facing': 'right', 'x': .3, 'y': .92, 'height': .62,
        'beats': [{'at': 0, 'action': 'idle'}, {'at': .1, 'action': 'walk', 'end_x': .55}, {'at': .55, 'action': 'gesture'}]})
    return entry


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('rig')
    r.add_argument('name')
    a = sub.add_parser('approve')
    a.add_argument('name')
    a.add_argument('--reviewed', action='store_true')
    args = ap.parse_args(argv)
    try:
        if args.cmd == 'rig':
            rg, qa = rig(args.name)
            d = folder(args.name)
            print(f'Rig written: {d / "rig.json"}')
            for v, vv in rg['views'].items():
                print(f'  {v}: body {vv["body_height"]}px, head {vv["proportions"]["head"]:.0%} of height, stride {vv["stride"]}px')
            print(f'  movements: {", ".join(rg["capabilities"]["actions"])}; expressions: {", ".join(rg["capabilities"]["expressions"])}')
            print(f'  pose QA: {qa["poses"]} poses, weakest joint {qa["min_overlap"]:.2f} ({qa["worst_joint"]}), foot slip {qa["max_foot_slip_px"]}px')
            for p in qa['problems']:
                print('  PROBLEM', p)
            print(f'Look at {d / "review-skeleton.png"} and {d / "review-poses.png"}')
            return 1 if qa['problems'] else 0
        entry = approve(args.name, args.reviewed)
        print(f'Approved {entry["id"]} (renderer skeleton_rig); example actor: {folder(args.name) / "actor-example.json"}')
        return 0
    except auto_rig.RigError as exc:
        print('The character does not follow the standard yet:')
        for p in exc.problems:
            print('  -', p)
        return 2
    except ValueError as exc:
        print('ERROR:', exc)
        return 2


if __name__ == '__main__':
    sys.exit(main())
