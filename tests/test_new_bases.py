"""V0.6.1b: three new standard bases cut from existing art (a man, a young
woman, a girl), nine looks made from them, the beard extra, wardrobe rows,
clothes that reach into the mouth sprites, and the Hindi role map."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from cartoon.catalog.asset_registry import registry
from cartoon.skeleton import looks, skeleton_rig as sk
from cartoon.skeleton import standard_character as sc
from cartoon.story.script_planner import plan

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import convert_to_standard as cv  # noqa: E402

MAN, WOMAN, GIRL = 'char_std_man', 'char_std_woman', 'char_std_girl'
NEW_LOOKS = {'char_kisan': MAN, 'char_dukandar': MAN, 'char_pujari': MAN, 'char_dada': MAN,
             'char_maa': WOMAN, 'char_sabziwali': WOMAN, 'char_chachi': WOMAN,
             'char_girl_b': GIRL, 'char_girl_c': GIRL}


def wardrobe(base):
    return looks.read_wardrobe(str(sk.RIGS[base][1]))


class TempLook:
    def __init__(self, name, base, look):
        self.name, self.base, self.look = name, base, look

    def __enter__(self):
        sk.install_look(self.name, self.base, self.look)
        return self.name

    def __exit__(self, *exc):
        sk.LOOKS.pop(self.name, None)
        sk.RIGS.pop(self.name, None)
        sk.clear_caches()


class NewBaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def test_bases_are_approved_full_characters(self):
        approved = sk.load_approved()
        for base, body, run in ((MAN, 'legs', True), (WOMAN, 'long_garment', False), (GIRL, 'long_garment', False)):
            with self.subTest(base=base):
                self.assertEqual(self.reg.inspect(base)['status'], 'ready')
                self.assertIn(base, approved)
                folder = ROOT / 'assets' / sc.FOLDER / base
                char = json.loads((folder / 'character.json').read_text(encoding='utf-8'))
                self.assertEqual(char['body_type'], body)
                qa = json.loads((folder / 'qa-report.json').read_text(encoding='utf-8'))
                self.assertEqual(qa['problems'], [])
                self.assertEqual(qa['max_foot_slip_px'], 0.0)
                actions = set(self.reg.entry(base)['actions'])
                self.assertTrue({'walk', 'talk', 'give', 'pick', 'eat', 'drink', 'serve', 'namaste'} <= actions)
                self.assertEqual('run' in actions, run)          # a long garment does not run

    def test_new_looks_are_ready_and_move_like_their_base(self):
        for name, base in NEW_LOOKS.items():
            with self.subTest(look=name):
                self.assertEqual(self.reg.inspect(name)['status'], 'ready')
                e = self.reg.entry(name)
                self.assertEqual(e['base'], base)
                self.assertEqual(set(e['actions']), set(self.reg.entry(base)['actions']))
                self.assertTrue((ROOT / 'assets' / e['file']).is_file())


class WardrobeTests(unittest.TestCase):
    def test_rows_are_checked_and_limit_a_material(self):
        good = json.loads((ROOT / 'assets' / sc.FOLDER / MAN / looks.WARDROBE).read_text(encoding='utf-8'))
        for rows in ([5, 5], [-1, 10], [1.5, 9], 'top', [1, 2, 3]):
            w = json.loads(json.dumps(good))
            w['materials']['kurta']['rows'] = rows
            with self.assertRaisesRegex(ValueError, 'rows is'):
                looks.validate_wardrobe(w, MAN)
        im = Image.new('RGBA', (8, 30), (90, 130, 165, 255))          # kurta blue everywhere
        rule = dict(good['materials']['kurta'], rows=[10, 20])
        weight = looks.raw_weight(im, rule)
        self.assertTrue((weight[10:21] > .99).all())
        self.assertEqual(weight[:10].max(), 0)
        self.assertEqual(weight[21:].max(), 0)

    def test_clothes_and_moustache_follow_into_the_mouth_sprites(self):
        reg = registry()
        self.assertEqual(reg.inspect('char_kisan')['status'], 'ready')
        w = wardrobe(MAN)
        base = sk.parts(MAN, 'front')
        kisan = sk.parts('char_kisan', 'front')
        eyes = looks.eye_mask(base)
        for part in ('mouth_wide', 'mouth_open', 'mouth_rest'):
            a, b = np.asarray(base[part]), np.asarray(kisan[part])
            kurta = looks.weights(base[part], part, w, ['kurta'], eyes)['kurta'] > .99
            self.assertGreater(kurta.sum(), 50, part)                  # the collar under the chin
            self.assertGreater(b[kurta][:, :3].min(1).mean(), 170, part)   # now the white kurta
            self.assertTrue(np.array_equal(a[:100], b[:100]), part)    # lips and teeth untouched
        dada = sk.parts('char_dada', 'front')['mouth_rest']
        hair = looks.weights(base['mouth_rest'], 'mouth_rest', w, ['hair'], eyes)['hair'] > .99
        self.assertGreater(hair.sum(), 100)
        self.assertGreater(np.asarray(dada)[hair][:, :3].min(1).mean(), 150)  # a white moustache


class BeardTests(unittest.TestCase):
    def test_beard_hangs_below_the_chin_keeps_the_mouth_and_ears(self):
        look = {'colors': {'hair': [236, 236, 232]}, 'extras': [{'kind': 'beard'}]}
        with TempLook('char_test_beard', MAN, look) as name:
            for view in ('front', 'side'):
                with self.subTest(view=view):
                    p = sk.parts(MAN, view)
                    face = sk.view_of(MAN, view)['face']
                    marks = looks.landmarks(p, face, view)
                    m = sk.head_pad(name, view)
                    alpha = np.asarray(sk.look_extras(name, view))[..., 3]
                    x0, y0, x1, y1 = marks['box']
                    hh = y1 - y0
                    my0 = face['mouth_region'][1]
                    chin = looks._chin(view, marks['mask'], my0, y1)
                    rows = np.nonzero((alpha > 128).any(1))[0] - m
                    self.assertGreater(rows.max(), chin + 2)               # hangs below the chin
                    self.assertLess(rows.max(), chin + .2 * hh)
                    lip = round(my0 + .5 * (chin - my0)) + m
                    if view == 'front':
                        cx = round(sum(e[0] for e in marks['eyes']) / len(marks['eyes'])) + m
                        ysb = round(min(e[1] for e in marks['eyes']) + .12 * hh)
                        lo, hi = np.nonzero(marks['mask'][ysb])[0][[0, -1]]
                        self.assertEqual(alpha[ysb + m, lo + m:lo + m + 4].max(), 0)    # ears stay bare
                        self.assertEqual(alpha[ysb + m, hi + m - 3:hi + m + 1].max(), 0)
                    else:
                        front = np.nonzero(marks['mask'][round(lip - m)])[0].max()
                        cx = round(front - .1 * (front - (x0 + x1) / 2)) + m
                    self.assertLess(alpha[lip, cx], 30)                     # the speaking mouth shows
                    above = alpha[m:m + int(chin) - 1] > 200                # on the face above the chin
                    mk = marks['mask']                                       # the head, one pixel wider
                    head = mk | np.roll(mk, 1, 0) | np.roll(mk, -1, 0) | np.roll(mk, 1, 1) | np.roll(mk, -1, 1)
                    outside = above[:, m:m + head.shape[1]] & ~head[:int(chin) - 1]
                    self.assertLess(outside.sum(), 10)

    def test_chin_is_found_from_the_head_outline(self):
        for view, expected in (('front', 110), ('side', 114)):
            p = sk.parts(MAN, view)
            face = sk.view_of(MAN, view)['face']
            marks = looks.landmarks(p, face, view)
            chin = looks._chin(view, marks['mask'], face['mouth_region'][1], marks['box'][3])
            self.assertLess(abs(chin - expected), 4, view)


class ConvertToolTests(unittest.TestCase):
    def test_repair_modes_reuse_the_arts_own_pixels(self):
        a = np.zeros((10, 10, 4), np.uint8)
        a[:5] = (200, 0, 0, 255)
        a[5:] = (0, 0, 200, 255)
        a[4:7, 3:7] = (0, 255, 0, 255)                                 # a leftover blob
        im = Image.fromarray(a, 'RGBA')
        box = [(3, 4), (6, 4), (6, 6), (3, 6)]
        v = np.asarray(cv.repair(im, box))
        self.assertFalse((v[4:7, 3:7, 1] > 0).any())                  # the green is gone
        self.assertGreater(v[4, 4, 0], v[6, 4, 0])                    # blends red above to blue below
        below = np.asarray(cv.repair(im, box, 'below'))
        self.assertTrue((below[4:7, 3:7] == (0, 0, 200, 255)).all())
        left = np.asarray(cv.repair(im, box, 'left'))
        self.assertTrue((left[4, 3:7] == a[4, 2]).all() and (left[6, 3:7] == a[6, 2]).all())
        other = Image.new('RGBA', (10, 10), (9, 9, 9, 255))
        copy = np.asarray(cv.repair(im, box, 'copy', other))
        self.assertTrue((copy[4:7, 3:7, :3] == 9).all())
        self.assertTrue((copy[0] == a[0]).all())                      # nothing outside changes

    def test_drop_color_clears_one_cloth_colour(self):
        a = np.zeros((4, 4, 4), np.uint8)
        a[:2] = (40, 160, 60, 255)                                    # skirt green
        a[2:] = (200, 140, 100, 255)                                  # skin
        out = np.asarray(cv.drop_color(Image.fromarray(a, 'RGBA'), {'hue': [70, 160], 'sat': [.3, 1]}))
        self.assertEqual(out[:2, :, 3].max(), 0)
        self.assertTrue((out[2:] == a[2:]).all())


class RoleMapTests(unittest.TestCase):
    def test_hindi_story_casts_the_new_characters(self):
        reg = registry()
        story, warnings = plan((ROOT / 'scripts' / 'nayi-fasal.txt').read_text(encoding='utf-8'), reg)
        self.assertEqual(warnings, [])
        self.assertEqual({k: v['asset'] for k, v in story['cast'].items()},
                         {'किसान': 'char_kisan', 'सोना': GIRL, 'सब्ज़ीवाली': 'char_sabziwali', 'चाची': 'char_chachi',
                          'गुड़िया': 'char_girl_b', 'दुकानदार': 'char_dukandar', 'पुजारी': 'char_pujari',
                          'दादा': 'char_dada', 'माँ': 'char_maa'})
        report = reg.preflight(story)
        self.assertTrue(report['ready_to_render'], report['errors'])
        done = {(a['role'], b.get('action') or b.get('posture')) for s in story['scenes'] for a in s['actors']
                for b in a.get('beats', [])}
        for row in (('किसान', 'eat'), ('सब्ज़ीवाली', 'give'), ('दादा', 'namaste'), ('माँ', 'serve'),
                    ('दादा', 'drink'), ('दादा', 'sleep'), ('चाची', 'walk')):
            self.assertIn(row, done)

    def test_common_role_words(self):
        reg = registry()
        text = "[मंदिर]\nपुजारी: आइए।\nपापा: जी।\nशिक्षिका: नमस्ते।\nबुआ: हाँ।\nसब्जीवाली: लो।"
        story, _ = plan(text, reg)
        self.assertEqual({k: v['asset'] for k, v in story['cast'].items()},
                         {'पुजारी': 'char_pujari', 'पापा': MAN, 'शिक्षिका': WOMAN, 'बुआ': 'char_chachi',
                          'सब्जीवाली': 'char_sabziwali'})


class GroundedSeatTests(unittest.TestCase):
    """A planned chair or charpai is low enough for the sitter's own legs."""
    def test_highest_grounded_seat_matches_the_seated_pose(self):
        for name in (MAN, 'char_std_kid_boy', 'char_std_grandmother'):
            v = sk.rig_of(name)['views']['side']
            ankle, top = v['joints']['ankle_near'][1], sk.max_grounded_seat(name) * v['body_height']
            for k, grounded in ((.97, True), (1.03, False)):
                pose = sk.solve_pose(name, 'side', 'idle', 0, 0, (0, 0), ('sit', 32), (top * k, 0., 0., 0.))
                foot = pose['feet']['near'][1][1]
                if grounded:
                    self.assertAlmostEqual(foot, ankle, delta=1., msg=(name, k))
                else:
                    self.assertLess(foot, ankle - 1., (name, k))

    def test_planned_seats_keep_the_feet_down(self):
        from cartoon.skeleton import seating
        reg = registry()
        text = "[कक्षा]\nपिता कुर्सी पर बैठ गए।\nबेटा कुर्सी पर बैठ गया।\n[आँगन]\nदादा चारपाई पर बैठ गए।"
        story, _ = plan(text, reg)
        checked = 0
        for scene in story['scenes']:
            props = {p['id']: p for p in scene['props']}
            for actor in scene['actors']:
                ref = actor.get('seat') or next((b['seat'] for b in actor.get('beats', []) if 'seat' in b), None)
                if not ref:
                    continue
                name = story['cast'][actor['role']]['asset']
                H = sk.rig_of(name)['views']['side']['body_height']
                geo = seating.geometry(props[ref], 960, 540)
                seat_h = seating.seat_params(geo, actor['height'] * 540, H, actor['facing'])[0]
                top = sk.max_grounded_seat(name) * H
                self.assertLess(seat_h, top, (actor['role'], props[ref]['asset']))
                self.assertGreater(seat_h, .8 * top, (actor['role'], props[ref]['asset']))
                checked += 1
        self.assertEqual(checked, 3)


if __name__ == '__main__':
    unittest.main()
