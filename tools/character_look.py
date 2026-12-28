"""V0.6.1a character looks: a new character from a standard base by changing clothes.

  python tools/character_look.py masks char_std_grandmother
      material map of a base (one colour per material) for checking its wardrobe.json
  python tools/character_look.py add char_nani --base char_std_grandmother \
          --look looks/nani.json --description "नानी (सफ़ेद साड़ी)" [--voice-style boodhi]
      checks the look, draws its preview assets/character_looks/<id>.png and a
      review sheet output/qa/looks/<id>.png, and writes the registry entry
      (with the base's rig and wardrobe hashes) and the character's voice.
      Running add again for the same id replaces that look.
  python tools/character_look.py refresh char_nani
      after the base's wardrobe.json or rig changed: redraws the look and
      re-approves it with the new hashes (look the review sheet over first)
  python tools/character_look.py preview char_nani
      redraws the preview and the review sheet of a registered look
"""
import argparse, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from PIL import Image, ImageDraw

from cartoon.skeleton import looks, skeleton_rig as sk
from cartoon.skeleton import standard_character as sc

MAP_COLORS = [(230, 40, 60), (40, 170, 70), (40, 90, 230), (240, 190, 20), (170, 60, 200), (20, 200, 210), (250, 120, 20)]
PREVIEW = 'character_looks'


def material_map(base, out):
    rig, folder = sk.RIGS[base]
    wardrobe = looks.read_wardrobe(str(folder))
    names = list(wardrobe['materials'])
    tiles = []
    for view in rig['views']:
        parts = sk.parts(base, view)
        body = [p for p in sk.view_of(base, view)['z_order'] if p in parts or p.startswith(('arm_', 'leg_'))]
        canvas = Image.new('RGBA', next(iter(parts.values())).size, (255, 255, 255, 255))
        marked = canvas.copy()
        for part, im in parts.items():
            if part.startswith(looks.FACE_SPRITE) or part == 'mouth_cut':
                continue
            canvas.alpha_composite(im)
            a = np.asarray(im, np.float32) / 255
            grey = np.repeat((a[..., :3] @ np.array([.3, .59, .11]))[..., None], 3, -1) * .55 + .45
            rgb = grey.copy()
            for i, (n, w) in enumerate(looks.weights(im, part, wardrobe, names, looks.eye_mask(parts)).items()):
                c = np.array(MAP_COLORS[names.index(n) % len(MAP_COLORS)]) / 255
                rgb = rgb * (1 - w[..., None]) + c * w[..., None]
            marked.alpha_composite(Image.fromarray(np.uint8(np.concatenate([rgb, a[..., 3:]], -1) * 255), 'RGBA'))
        tiles += [canvas, marked]
    legend = Image.new('RGBA', (220, 26 * len(names) + 10), (255, 255, 255, 255))
    d = ImageDraw.Draw(legend)
    for i, n in enumerate(names):
        d.rectangle((8, 8 + 26 * i, 28, 26 + 26 * i), fill=MAP_COLORS[i % len(MAP_COLORS)])
        d.text((36, 10 + 26 * i), n, fill=(0, 0, 0))
    tiles.append(legend)
    _sheet(tiles, out, scale=1.4)


def _sheet(tiles, out, scale=1.):
    W = sum(round(t.width * scale) for t in tiles) + 8 * len(tiles)
    H = max(round(t.height * scale) for t in tiles)
    sheet = Image.new('RGB', (W, H), (222, 222, 222))
    x = 0
    for t in tiles:
        t = t.resize((round(t.width * scale), round(t.height * scale)), Image.Resampling.LANCZOS)
        bg = Image.new('RGBA', t.size, (255, 255, 255, 255))
        bg.alpha_composite(t)
        sheet.paste(bg.convert('RGB'), (x, 0))
        x += t.width + 8
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(out)


def install_from_registry(name):
    from cartoon.catalog.asset_registry import AssetRegistry
    reg = AssetRegistry()
    e = reg.entry(name)
    if not e.get('base'):
        raise SystemExit(f'{name} is not a look (it has no base)')
    if name not in sk.RIGS:
        sk.install_look(name, e['base'], e['look'])
    return e


def preview(name, assets=ROOT / 'assets', qa=ROOT / 'output' / 'qa' / 'looks'):
    if name not in sk.LOOKS:
        install_from_registry(name)
    front = sk.pose_image(name, 'front', 'idle', 0, sk.AMOUNTS)
    front = front.crop(front.getbbox())
    path = Path(assets) / PREVIEW / f'{name}.png'
    path.parent.mkdir(parents=True, exist_ok=True)
    front.save(path)
    print(path)
    rig = sk.rig_of(name)
    tiles = []
    H = {v: rig['views'][v]['body_height'] for v in rig['views']}
    for view in rig['views']:
        poses = [('idle', 0, ('stand', 0), None), ('walk', 12, ('stand', 0), None), ('talk', 6, ('stand', 0), None),
                 ('eat', 12, ('stand', 0), None)]
        if view in rig['capabilities'].get('postures', {}).get('sit', []):
            seat = tuple(round(c * H[view], 2) for c in sk.QA_SEATS['chair'][:3]) + (0.,)
            poses.append(('idle', 0, ('sit', sk.SETTLE_STEPS), seat))
        for action, ph, posture, seat in poses:
            if action in rig['capabilities']['actions']:
                im = sk.pose_image(name, view, action, ph, sk.AMOUNTS, (0, 0), 'mouth_open' if action == 'talk' else 'mouth_rest',
                                   None, posture, seat)
                tiles.append(im.crop(im.getbbox()))
    _sheet(tiles, Path(qa) / f'{name}.png', scale=.8)


DEFAULT_MANIFEST = ROOT / 'assetRegistry.json'
DEFAULT_CHANNEL = ROOT / 'channel.config.json'


def _look_arg(text):
    import json
    p = Path(text)
    raw = p.read_text(encoding='utf-8') if p.suffix == '.json' and p.is_file() else text
    return json.loads(raw)


def add(name, base, look, description, voice_style=None, manifest=DEFAULT_MANIFEST, assets=ROOT / 'assets',
        channel=DEFAULT_CHANNEL):
    import json
    from cartoon.catalog.asset_registry import AssetRegistry, ID_RE, LOOK_FOLDER
    if not ID_RE.fullmatch(name) or not name.startswith('char_'):
        raise SystemExit('A look id looks like char_nani')
    data = json.loads(Path(manifest).read_text(encoding='utf-8'))
    by_id = {a['id']: k for k, a in enumerate(data['assets'])}
    if base not in by_id or data['assets'][by_id[base]].get('renderer') != 'skeleton_rig' or data['assets'][by_id[base]].get('base'):
        raise SystemExit(f'{base} is not a registered standard character')
    if name in by_id and not data['assets'][by_id[name]].get('base'):
        raise SystemExit(f'{name} is already a registered asset that is not a look')
    b = data['assets'][by_id[base]]
    sk.LOOKS.pop(name, None)
    sk.RIGS.pop(name, None)
    sk.install_look(name, base, look)
    folder = sk.RIGS[base][1]
    entry = {'id': name, 'type': 'character', 'group': 'standard', 'description': description, 'source': 'project',
             'status': 'approved', 'renderer': 'skeleton_rig', 'file': f'{LOOK_FOLDER}/{name}.png', 'base': base, 'look': look,
             'rig_sha256': sk.rig_sha(folder), 'wardrobe_sha256': sc.file_sha(folder / looks.WARDROBE),
             'actions': b['actions'], 'expressions': b['expressions'], 'gender': b['gender'],
             'character_views': b['character_views'], 'voice_style': voice_style or b.get('voice_style', 'samanya'),
             'art_origin': f'look of {base}: recoloured parts and drawn extras (tools/character_look.py); no new painting'}
    preview(name, assets)
    if name in by_id:
        data['assets'][by_id[name]] = entry
    else:
        data['assets'].insert(max(k for k, a in enumerate(data['assets']) if a['id'] == base or a.get('base') == base) + 1, entry)
    staged = Path(str(manifest) + '.look.tmp')
    try:
        staged.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        issues = AssetRegistry(staged, assets).inspect(name)['issues']
        if issues:
            raise SystemExit(f'{name}: ' + '; '.join(issues))
        staged.replace(manifest)
    finally:
        staged.unlink(missing_ok=True)
    ch = json.loads(Path(channel).read_text(encoding='utf-8'))
    voices = ch.setdefault('settings', {}).setdefault('characterVoices', {})
    if voices.get(name) != entry['voice_style']:
        voices[name] = entry['voice_style']
        Path(channel).write_text(json.dumps(ch, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'{name}: registered as a look of {base}')
    return entry


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('masks', 'add', 'refresh', 'preview'))
    ap.add_argument('id')
    ap.add_argument('--base')
    ap.add_argument('--look', help='a .json file or the JSON text of the look')
    ap.add_argument('--description')
    ap.add_argument('--voice-style')
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.command == 'masks':
        material_map(a.id, a.out or ROOT / 'output' / 'qa' / 'looks' / f'{a.id}-materials.png')
    elif a.command == 'add':
        if not (a.base and a.look and a.description):
            raise SystemExit('add needs --base, --look and --description')
        try:
            add(a.id, a.base, _look_arg(a.look), a.description, a.voice_style)
        except ValueError as exc:
            raise SystemExit(str(exc))
    elif a.command == 'refresh':
        import json
        e = next((x for x in json.loads(DEFAULT_MANIFEST.read_text(encoding='utf-8'))['assets'] if x['id'] == a.id), None)
        if not e or not e.get('base'):
            raise SystemExit(f'{a.id} is not a registered look')
        try:
            add(a.id, e['base'], e['look'], e['description'], e.get('voice_style'))
        except ValueError as exc:
            raise SystemExit(str(exc))
    else:
        preview(a.id)


if __name__ == '__main__':
    main()
