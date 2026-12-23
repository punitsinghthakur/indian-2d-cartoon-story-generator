"""V0.5.0 Universal Auto Rig Generator: standardized layered characters.

Synthetic figures with known joints check the generator itself; the two
characters cut from existing project art check real painted parts, the
registry, preflight and the frame renderer.
"""
import json, math, re, shutil, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
from PIL import Image, ImageOps
import auto_rig
import skeleton_motion as motion
import skeleton_rig as sk
import standard_character as sc
from synthetic_character import make_character

REAL = ('char_std_kid_boy', 'char_std_grandmother')


class Synthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.chars = {}
        for name, body, kw in (('char_test_child', 'legs', dict(height=360, head=.30, upper_arm=.14, forearm=.12, thigh=.18, shin=.17)),
                               ('char_test_tall', 'legs', dict(height=560, head=.16, upper_arm=.19, forearm=.17, thigh=.25, shin=.24)),
                               ('char_test_sari', 'long_garment', dict(height=480))):
            folder, truth = make_character(cls.tmp, name, body, accessory=(name == 'char_test_tall'), **kw)
            rig = auto_rig.build(folder)
            auto_rig.write_json(folder / 'rig.json', rig)
            sk.install(rig, folder)
            cls.chars[name] = (folder, truth, rig)

    @classmethod
    def tearDownClass(cls):
        for name in cls.chars:
            sk.uninstall(name)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_joints_match_ground_truth_for_any_proportions(self):
        for name, (_, truth, rig) in self.chars.items():
            for view, joints in truth.items():
                got = rig['views'][view]['joints']
                for j, p in joints.items():
                    limit = 9 if j == 'neck' else 24 if (j.startswith('ankle') and rig['body_type'] == 'long_garment') else 4
                    self.assertLessEqual(math.dist(got[j], p), limit, (name, view, j, got[j], p))

    def test_rig_describes_height_proportion_ground_and_layers(self):
        child, tall = self.chars['char_test_child'][2], self.chars['char_test_tall'][2]
        for rig in (child, tall):
            self.assertEqual(rig['status'], 'draft')
            self.assertEqual(rig['capabilities']['actions'], list(motion.ACTIONS))
            for v in rig['views'].values():
                self.assertEqual(v['ground'] - v['top'], v['body_height'])
                self.assertIn('head', v['z_order'])
        self.assertGreater(child['views']['side']['proportions']['head'], tall['views']['side']['proportions']['head'])
        # Gait is measured from each character's own legs, not a constant.
        self.assertGreater(tall['views']['side']['stride'], child['views']['side']['stride'])
        acc = tall['views']['side']['z_order']
        self.assertEqual(acc.index('acc_scarf'), acc.index('torso') + 1)

    def test_every_movement_reuses_without_character_code(self):
        for name, (_, _, rig) in self.chars.items():
            for view in rig['views']:
                for action in motion.ACTIONS:
                    for ph in (0, 12, 24, 36):
                        q = sk.qa_pose(name, view, action, ph, sk.AMOUNTS)
                        self.assertGreaterEqual(q['min_overlap'], sk.QA_MIN_OVERLAP, (name, view, action, ph, q['joint_overlap']))
                        self.assertGreaterEqual(q['connected'], sk.CONNECTED)
                        self.assertLessEqual(q['foot_slip_px'], sk.QA_MAX_SLIP)

    def test_walk_moves_feet_and_arms(self):
        name = 'char_test_child'
        stride = self.chars[name][2]['views']['side']['stride']
        rest = sk.solve_pose(name, 'side', 'idle', 0, 0)
        poses = [sk.solve_pose(name, 'side', 'walk', ph, sk.AMOUNTS) for ph in range(0, sk.PHASES, 4)]
        apart = max(abs(p['feet']['near'][1][0] - p['feet']['far'][1][0]) for p in poses)
        self.assertGreater(apart, .6 * stride)
        self.assertTrue(any(p['arms']['near'][1] != rest['arms']['near'][1] for p in poses))

    def test_side_mirror_and_deterministic_frames(self):
        name = 'char_test_child'
        r, x, y = sk.sprite(name, 'side', 300, 'right', 'walk', 8, sk.AMOUNTS)
        l, X, Y = sk.sprite(name, 'side', 300, 'left', 'walk', 8, sk.AMOUNTS)
        self.assertEqual(ImageOps.mirror(r).tobytes(), l.tobytes())
        self.assertEqual((x + X, y), (r.width, Y))
        sk.clear_caches()
        again = sk.sprite(name, 'side', 300, 'right', 'walk', 8, sk.AMOUNTS)[0]
        self.assertEqual(again.tobytes(), r.tobytes())

    def test_auto_view_follows_walk_heading(self):
        rig = self.chars['char_test_child'][2]
        pick = lambda dx, dy: sk.select_view({'character_view': 'auto', '_walk_state': {'heading': (dx, dy)}}, rig)
        self.assertEqual(pick(1, .1), ('side', 'right'))
        self.assertEqual(pick(-1, .1), ('side', 'left'))
        self.assertEqual(pick(.1, 1)[0], 'front')
        self.assertEqual(pick(.1, -1)[0], 'side')       # no back art: profile, never a guess

    def test_generator_contains_no_character_names(self):
        for f in ('auto_rig.py', 'skeleton_rig.py', 'skeleton_motion.py', 'standard_character.py'):
            text = (ROOT / f).read_text(encoding='utf-8')
            self.assertIsNone(re.search(r"['\"]char_[a-z]", text), f)


class Rejections(unittest.TestCase):
    """Drawings that break the standard get a clear, fixable message."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.folder, _ = make_character(self.tmp, 'char_test_bad', 'legs')

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def problems(self):
        with self.assertRaises(auto_rig.RigError) as cm:
            auto_rig.build(self.folder)
        return ' | '.join(cm.exception.problems)

    def test_missing_part(self):
        (self.folder / 'side' / 'forearm_near.png').unlink()
        self.assertIn('missing parts forearm_near', self.problems())

    def test_unknown_file_and_wrong_canvas(self):
        shutil.copy(self.folder / 'side' / 'head.png', self.folder / 'side' / 'haed.png')
        self.assertIn('unknown part files haed', self.problems())
        (self.folder / 'side' / 'haed.png').unlink()
        Image.new('RGBA', (40, 40), (0, 0, 0, 0)).save(self.folder / 'front' / 'head.png')
        self.assertIn('same canvas size', self.problems())

    def test_part_in_two_pieces(self):
        p = self.folder / 'side' / 'hand_near.png'
        im = Image.open(p).convert('RGBA')
        box = im.getchannel('A').getbbox()
        # A detached copy beside the hand, within the same rows.
        im.alpha_composite(im.crop(box), (max(0, box[0] - (box[2] - box[0]) - 8), box[1]))
        im.save(p)
        self.assertIn('hand_near: broken into separate pieces', self.problems())

    def test_parts_that_do_not_touch(self):
        p = self.folder / 'side' / 'forearm_near.png'
        im = Image.open(p).convert('RGBA')
        out = Image.new('RGBA', im.size)
        out.alpha_composite(im, (0, 60))
        out.save(p)
        msg = self.problems()
        self.assertTrue('elbow' in msg or 'wrist' in msg, msg)

    def test_manifest_errors(self):
        m = json.loads((self.folder / 'character.json').read_text(encoding='utf-8'))
        m.update(body_type='robot', views=['front'])
        (self.folder / 'character.json').write_text(json.dumps(m), encoding='utf-8')
        msg = self.problems()
        self.assertIn('body_type', msg)
        self.assertIn('views must list "side" and "front"', msg)


class ConvertedCharacters(unittest.TestCase):
    """Two real painted characters, cut into parts once and auto-rigged."""

    def test_registered_ready_and_unchanged(self):
        from asset_registry import registry
        reg = registry()
        for name in REAL:
            st = reg.inspect(name)
            self.assertEqual(st['status'], 'ready', st)
            e = reg.entry(name)
            self.assertEqual(e['renderer'], 'skeleton_rig')
            rig = sk.rig_of(name)
            self.assertEqual(rig['status'], 'approved')
            fresh = auto_rig.build(ROOT / 'assets' / sc.FOLDER / name)
            self.assertEqual({k: v for k, v in rig.items() if k != 'qa'} | {'status': 'draft'}, fresh)
            self.assertEqual(rig['qa']['problems'], [])
        self.assertEqual(sk.rig_of('char_std_grandmother')['body_type'], 'long_garment')

    def test_auto_joints_agree_with_hand_measured_rigs(self):
        import character_views as cv
        import village_turnaround_rigs as vt
        kid = sk.rig_of('char_std_kid_boy')['views']['side']['joints']
        for j, ref in (('elbow_near', cv.SIDE_ARM[1]), ('wrist_near', cv.SIDE_ARM[2]), ('knee_near', cv.SIDE_LEG[1]), ('neck', cv.SIDE_NECK)):
            self.assertLess(math.dist(kid[j], ref), 4, j)
        for j, ref in (('shoulder_near', cv.SIDE_ARM[0]),):
            self.assertLess(math.dist(kid[j], ref), 6, j)
        gm = sk.rig_of('char_std_grandmother')['views']['side']['joints']
        arm = vt.RIGS['char_grandmother']['arm']
        for j, ref in zip(('shoulder_near', 'elbow_near', 'wrist_near'), arm):
            self.assertLess(math.dist(gm[j], ref), 8, j)

    def test_tampered_part_is_refused(self):
        from asset_registry import AssetRegistry, DEFAULT_MANIFEST
        tmp = Path(tempfile.mkdtemp())
        try:
            src = ROOT / 'assets' / sc.FOLDER / 'char_std_kid_boy'
            dst = tmp / sc.FOLDER / 'char_std_kid_boy'
            shutil.copytree(src, dst)
            im = Image.open(dst / 'side' / 'head.png').convert('RGBA')
            im.putpixel((90, 60), (255, 0, 0, 255))
            im.save(dst / 'side' / 'head.png')
            st = AssetRegistry(DEFAULT_MANIFEST, tmp).inspect('char_std_kid_boy')
            self.assertEqual(st['status'], 'invalid')
            self.assertIn('part art changed', ' '.join(st['issues']))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_line_endings_do_not_change_hashes(self):
        """git checks the JSON files out with CRLF on Windows and LF on Linux CI."""
        from asset_registry import AssetRegistry, DEFAULT_MANIFEST
        for ending in (b'\n', b'\r\n'):
            tmp = Path(tempfile.mkdtemp())
            try:
                for name in REAL:
                    src = ROOT / 'assets' / sc.FOLDER / name
                    dst = tmp / sc.FOLDER / name
                    shutil.copytree(src, dst)
                    for f in dst.glob('*.json'):
                        f.write_bytes(f.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', ending))
                    self.assertEqual(sk.rig_sha(dst), sk.rig_sha(src))
                    st = AssetRegistry(DEFAULT_MANIFEST, tmp).inspect(name)
                    self.assertEqual(st['status'], 'ready', (ending, st))
            finally:
                shutil.rmtree(tmp, ignore_errors=True)

    def story(self, **actor):
        a = {'asset': 'char_std_kid_boy', 'id': 'kid', 'x': .3, 'y': .9, 'height': .6, **actor}
        return {'title': 't', 'scenes': [{'background': 'bg_village_day', 'duration': 3, 'actors': [a],
                                          'speech': [{'speaker': 'kid', 'text': 'नमस्ते'}]}]}

    def test_preflight_accepts_supported_and_refuses_the_rest(self):
        from asset_registry import registry, AssetPreflightError
        reg = registry()
        ok = self.story(beats=[{'at': 0, 'action': 'walk', 'end_x': .5}, {'at': .5, 'action': 'gesture'}], character_view='side')
        reg.assert_ready(ok)
        for bad in (dict(action='sit'), dict(character_view='back'), dict(character_view='auto'),
                    dict(action='talk', expression='happy'),
                    dict(held_props=[{'asset': 'prop_bucket_well', 'hand': 'right', 'height': .2}])):
            with self.assertRaises(AssetPreflightError, msg=bad):
                reg.assert_ready(self.story(**bad))

    def test_frames_render_walk_and_lip_sync(self):
        import render
        scene = {'background': 'bg_village_day', 'duration': 4.,
                 'actors': [{'asset': 'char_std_grandmother', 'id': 'dadi', 'x': .25, 'y': .92, 'height': .62, 'character_view': 'front'},
                            {'asset': 'char_std_kid_boy', 'id': 'kid', 'x': .5, 'y': .93, 'height': .55, 'character_view': 'side',
                             'beats': [{'at': 0, 'action': 'walk', 'end_x': .75}]}],
                 '_speech_activity': [{'character': 'dadi', 'start': 0., 'end': 4., 'hz': 25,
                                       'envelope': [(.9 if (i // 3) % 2 else .05) for i in range(100)]}]}
        frames = [render.draw_frame(scene, t, 480, 270) for t in (.5, .62, 1.5)]
        self.assertNotEqual(frames[0].tobytes(), frames[1].tobytes())
        self.assertNotEqual(frames[0].tobytes(), frames[2].tobytes())
        x = __import__('choreography').skeleton_parameters
        a = scene['actors'][1]
        _, act, p = x(a, 1.5, scene, 150, 480)
        self.assertEqual(act, 'walk')


if __name__ == '__main__':
    unittest.main()
