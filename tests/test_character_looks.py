"""V0.6.1a: new characters from a standard base by changing clothes.

A look recolours the base's materials (wardrobe.json) and draws simple head
extras. The body, joints and every movement stay the base's own, so a look
needs registry data only."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from cartoon.catalog.asset_registry import AssetRegistry, registry
from cartoon.skeleton import looks, skeleton_rig as sk
from cartoon.skeleton import standard_character as sc
from cartoon.story.script_planner import plan

ROOT = Path(__file__).resolve().parents[1]
GM, KID = 'char_std_grandmother', 'char_std_kid_boy'
LOOKS = ('char_nani', 'char_padosan_amma', 'char_kid_boy_b', 'char_kid_boy_c')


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


class LookValidationTests(unittest.TestCase):
    def test_bad_looks_are_refused_with_a_reason(self):
        w = wardrobe(GM)
        bad = [({}, 'look has only'),
               ({'colors': {'lungi': [1, 2, 3]}}, "unknown material 'lungi'"),
               ({'colors': {'saree': [1, 2, 300]}}, 'values 0..255'),
               ({'print': {'on': 'saree', 'pattern': 'zigzag', 'color': [1, 2, 3]}}, 'pattern is one of'),
               ({'print': {'on': 'saree', 'pattern': 'dots', 'color': [1, 2, 3], 'size': 9}}, 'size is 0.4..2.5'),
               ({'extras': [{'kind': 'crown'}]}, 'each has a kind'),
               ({'extras': [{'kind': 'glasses'}, {'kind': 'glasses'}]}, 'each kind at most once'),
               ({'extras': [{'kind': 'topi'}, {'kind': 'pagdi'}]}, 'cannot be worn together')]
        for look, msg in bad:
            with self.assertRaises(ValueError) as cm:
                looks.validate_look(look, w)
            self.assertIn(msg, str(cm.exception), look)

    def test_bad_wardrobes_are_refused(self):
        good = json.loads((ROOT / 'assets' / sc.FOLDER / GM / looks.WARDROBE).read_text(encoding='utf-8'))
        cases = [({**good, 'schema': 'x'}, 'needs schema'),
                 ({**good, 'materials': {'a': {'hue': [0, 10], 'sat': [.5, .2], 'val': [0, 1]}}}, 'from low to high'),
                 ({**good, 'materials': {'a': {'hue': [0, 10], 'sat': [0, 1], 'val': [0, 1], 'exclude': ['b']}}}, 'exclude names other'),
                 ({**good, 'materials': {'a': {'hue': [0, 10], 'sat': [0, 1], 'val': [0, 1], 'min_width': 40}}}, 'min_width')]
        for w, msg in cases:
            with self.assertRaises(ValueError) as cm:
                looks.validate_wardrobe(w, GM)
            self.assertIn(msg, str(cm.exception))

    def test_a_look_needs_a_standard_base(self):
        with self.assertRaises(ValueError):
            sk.install_look('char_test_x', 'char_grandmother', {'colors': {}})
        with TempLook('char_test_first', GM, {'colors': {'saree': [10, 20, 30]}}):
            with self.assertRaisesRegex(ValueError, 'not an installed standard character'):
                sk.install_look('char_test_second', 'char_test_first', {'colors': {}})


class RecolourTests(unittest.TestCase):
    def test_only_the_named_material_changes_and_shading_stays(self):
        with TempLook('char_test_blue', GM, {'colors': {'saree': [30, 60, 170]}}) as name:
            w = wardrobe(GM)
            for view in ('side', 'front'):
                base, new = sk.parts(GM, view), sk.parts(name, view)
                self.assertEqual(set(base), set(new))
                for part in base:
                    a, b = np.asarray(base[part]), np.asarray(new[part])
                    self.assertTrue(np.array_equal(a[..., 3], b[..., 3]), part)    # silhouette unchanged
                    ws = looks.weights(base[part], part, w, ['saree'], looks.eye_mask(base))
                    free = (ws['saree'] == 0) if 'saree' in ws else np.ones(a.shape[:2], bool)
                    self.assertTrue(np.array_equal(a[free], b[free]), part)          # nothing else touched
                    if 'saree' in ws and (ws['saree'] > .99).sum() > 200:
                        sel = ws['saree'] > .99
                        mean = b[sel][:, :3].mean(0)
                        self.assertGreater(mean[2], mean[0] + 40, part)               # now blue
                        va, vb = a[sel][:, :3].max(1).astype(float), b[sel][:, :3].max(1).astype(float)
                        self.assertGreater(np.corrcoef(va, vb)[0, 1], .9, part)       # folds keep their shading

    def test_border_and_jewelry_are_told_apart(self):
        with TempLook('char_test_border', GM, {'colors': {'border': [200, 20, 20]}}) as name:
            for view in ('side', 'front'):
                torso_base = np.asarray(sk.parts(GM, view)['torso'], float)
                torso = np.asarray(sk.parts(name, view)['torso'], float)
                changed = np.abs(torso - torso_base)[..., :3].max(-1) > 40
                self.assertGreater(changed.sum(), 900, view)                       # the pallu band
                arms = [p for p in sk.parts(GM, view) if p.startswith('forearm_')]
                for p in arms:                                                     # bangles stay gold
                    self.assertTrue(np.array_equal(np.asarray(sk.parts(GM, view)[p]), np.asarray(sk.parts(name, view)[p])), p)

    def test_print_and_pose_geometry(self):
        look = {'colors': {'shirt': [240, 240, 236]}, 'print': {'on': 'shirt', 'pattern': 'checks', 'color': [200, 30, 30]}}
        with TempLook('char_test_checks', KID, look) as name:
            for view, action, ph, posture, seat in (('side', 'walk', 12, ('stand', 0), None), ('front', 'eat', 12, ('stand', 0), None),
                                                    ('side', 'idle', 0, ('sit', sk.SETTLE_STEPS), (144.6, 0., 0., 0.))):
                a = sk.pose_image(KID, view, action, ph, sk.AMOUNTS, posture=posture, seat=seat)
                b = sk.pose_image(name, view, action, ph, sk.AMOUNTS, posture=posture, seat=seat)
                self.assertEqual(a.size, b.size)
                self.assertTrue(np.array_equal(np.asarray(a)[..., 3], np.asarray(b)[..., 3]), (view, action))
            torso = np.asarray(sk.parts(name, 'front')['torso'])
            red = (torso[..., 0] > 150) & (torso[..., 1] < 90) & (torso[..., 3] > 200)
            self.assertGreater(red.sum(), 300)


class ExtrasTests(unittest.TestCase):
    def test_extras_ride_on_the_head_and_leave_the_body(self):
        look = {'extras': [{'kind': 'pagdi'}, {'kind': 'moustache'}, {'kind': 'glasses'}, {'kind': 'tilak'}]}
        with TempLook('char_test_extras', KID, look) as name:
            for view in ('side', 'front'):
                pad = sk.head_pad(name, view)
                self.assertGreater(pad, 0)
                base_head = sk.head_image(KID, view)
                head = sk.head_image(name, view)
                self.assertEqual(head.size, (base_head.width + 2 * pad, base_head.height + 2 * pad))
                above = np.asarray(head)[:pad, :, 3]
                self.assertGreater((above > 128).sum(), 200, view)      # the turban rises above the hair
                for action, ph in (('idle', 0), ('nod', 12), ('walk', 6)):
                    a = np.asarray(sk.pose_image(KID, view, action, ph, sk.AMOUNTS))[..., 3]
                    b = np.asarray(sk.pose_image(name, view, action, ph, sk.AMOUNTS))[..., 3]
                    # Nothing of the body disappears (the padded head is resampled
                    # alike; only faint edge pixels may differ by a few levels).
                    self.assertEqual(((a >= 64) & (b < 32)).sum(), 0, (view, action))
                    self.assertGreater(((b >= 128) & (a == 0)).sum(), 300, (view, action))
            self.assertEqual(sk.head_pad(KID, 'side'), 0)


class RegistryAndPlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def test_sample_looks_are_ready_and_take_the_base_movements(self):
        base_caps = {b: set(self.reg.entry(b)['actions']) for b in (GM, KID)}
        for name in LOOKS:
            st = self.reg.inspect(name)
            self.assertEqual(st['status'], 'ready', st)
            e = self.reg.entry(name)
            self.assertEqual(set(e['actions']), base_caps[e['base']])
            self.assertIn(name, sk.LOOKS)
            self.assertNotIn(name, sk.load_approved())        # rig audits see bases only
            self.assertTrue((ROOT / 'assets' / e['file']).is_file())

    def test_changed_wardrobe_or_bad_entry_is_reported(self):
        data = json.loads((ROOT / 'assetRegistry.json').read_text(encoding='utf-8'))
        tmp = Path(tempfile.mkdtemp())
        try:
            for a in data['assets']:
                if a['id'] == 'char_nani':
                    a['wardrobe_sha256'] = '0' * 64
            (tmp / 'r.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            st = AssetRegistry(tmp / 'r.json').inspect('char_nani')
            self.assertEqual(st['status'], 'invalid')
            self.assertIn('character_look.py refresh char_nani', st['issues'][0])
            for a in data['assets']:
                if a['id'] == 'char_nani':
                    a['base'] = 'char_kid_boy_b'
            (tmp / 'r.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'not another look'):
                AssetRegistry(tmp / 'r.json')
        finally:
            shutil.rmtree(tmp)
            sk.LOOKS.pop('char_nani', None)
            sk.RIGS.pop('char_nani', None)
            registry_again = AssetRegistry()
            self.assertIn('char_nani', sk.LOOKS, registry_again)

    def test_hindi_story_gives_each_person_their_own_look(self):
        text = (ROOT / 'scripts' / 'nani-ka-ghar.txt').read_text(encoding='utf-8')
        story, warnings = plan(text, self.reg)
        self.assertEqual(warnings, [])
        self.assertEqual({k: v['asset'] for k, v in story['cast'].items()},
                         {'मोनू': KID, 'सोनू': 'char_kid_boy_b', 'चिंटू': 'char_kid_boy_c', 'दादी': GM,
                          'नानी': 'char_nani', 'पड़ोसन': 'char_padosan_amma'})
        report = self.reg.preflight(story)
        self.assertTrue(report['ready_to_render'], report['errors'])
        kitchen = story['scenes'][-1]
        acts = {a['role']: [b.get('action') for b in a.get('beats', [])] for a in kitchen['actors']}
        self.assertIn('serve', acts['नानी'])
        self.assertIn('eat', acts['चिंटू'])


if __name__ == '__main__':
    unittest.main()
