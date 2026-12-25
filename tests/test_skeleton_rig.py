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
from cartoon.skeleton import auto_rig
from cartoon.skeleton import skeleton_motion as motion
from cartoon.skeleton import skeleton_rig as sk
from cartoon.skeleton import standard_character as sc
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
                for action, views in rig['capabilities']['action_views'].items():
                    if view not in views:
                        continue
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
            text = (ROOT / 'cartoon' / 'skeleton' / f).read_text(encoding='utf-8')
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
        from cartoon.catalog.asset_registry import registry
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
        from cartoon.views import character_views as cv
        from cartoon.rigs import village_turnaround_rigs as vt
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
        from cartoon.catalog.asset_registry import AssetRegistry, DEFAULT_MANIFEST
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
        from cartoon.catalog.asset_registry import AssetRegistry, DEFAULT_MANIFEST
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
        from cartoon.catalog.asset_registry import registry, AssetPreflightError
        reg = registry()
        ok = self.story(beats=[{'at': 0, 'action': 'walk', 'end_x': .5}, {'at': .5, 'action': 'gesture'}], character_view='side')
        reg.assert_ready(ok)
        for bad in (dict(action='sit'), dict(character_view='back'), dict(character_view='auto'),
                    dict(action='talk', expression='happy'),
                    dict(held_props=[{'asset': 'prop_bucket_well', 'hand': 'right', 'height': .2}])):
            with self.assertRaises(AssetPreflightError, msg=bad):
                reg.assert_ready(self.story(**bad))

    def test_frames_render_walk_and_lip_sync(self):
        from cartoon.scene import render
        scene = {'background': 'bg_village_day', 'duration': 4.,
                 'actors': [{'asset': 'char_std_grandmother', 'id': 'dadi', 'x': .25, 'y': .92, 'height': .62, 'character_view': 'front'},
                            {'asset': 'char_std_kid_boy', 'id': 'kid', 'x': .5, 'y': .93, 'height': .55, 'character_view': 'side',
                             'beats': [{'at': 0, 'action': 'walk', 'end_x': .75}]}],
                 '_speech_activity': [{'character': 'dadi', 'start': 0., 'end': 4., 'hz': 25,
                                       'envelope': [(.9 if (i // 3) % 2 else .05) for i in range(100)]}]}
        frames = [render.draw_frame(scene, t, 480, 270) for t in (.5, .62, 1.5)]
        self.assertNotEqual(frames[0].tobytes(), frames[1].tobytes())
        self.assertNotEqual(frames[0].tobytes(), frames[2].tobytes())
        from cartoon.story import choreography
        x = choreography.skeleton_parameters
        a = scene['actors'][1]
        _, act, p, bob = x(a, 1.5, scene, 150, 480)
        self.assertEqual(act, 'walk')



class ActionLibrary(unittest.TestCase):
    """V0.5.1 reusable actions and postures on every standardized character."""

    SEAT = (.30, 0., 0., 0.)
    BED = (.30, -.12, -.42, -.2)

    def seat(self, name, st):
        h = sk.rig_of(name)['views']['side']['body_height']
        return tuple(round(c * h, 2) for c in st[:3]) + (st[3],)

    def test_capabilities_follow_body_type_and_view(self):
        kid, dadi = (sk.rig_of(n)['capabilities'] for n in REAL)
        self.assertIn('run', kid['actions'])
        self.assertNotIn('run', dadi['actions'])            # a long garment shows no running stride
        for caps in (kid, dadi):
            self.assertEqual(caps['action_views']['pick'], ['side'])
            self.assertEqual(caps['action_views']['eat'], ['side'])
            self.assertEqual(caps['action_views']['namaste'], ['side', 'front'])
            self.assertEqual(caps['postures']['sit'], ['side'])
            self.assertEqual(caps['postures']['sleep'], ['side'])
            self.assertTrue({'namaste', 'point', 'eat', 'cook', 'serve', 'give'} <= set(caps['actions']))
        self.assertTrue(motion.posture_allows('sit', 'eat'))
        self.assertFalse(motion.posture_allows('sit', 'walk'))
        self.assertFalse(motion.posture_allows('sleep', 'talk'))

    def test_v050_movements_keep_their_rigid_path(self):
        # Upright movements never bend the spine, turn a wrist or use IK.
        for name in REAL:
            for view in ('side', 'front'):
                for action in motion.V050_ACTIONS:
                    pose = sk.solve_pose(name, view, action, 12, sk.AMOUNTS)
                    self.assertNotIn('spine', pose)
                    self.assertEqual(pose['reach'], {})
                    self.assertEqual(pose['wrist_turn'], {})

    def test_hands_meet_and_reach(self):
        for name in REAL:
            for view in ('side', 'front'):
                q = sk.qa_pose(name, view, 'namaste', 0, sk.AMOUNTS)
                self.assertLess(q['hands_apart'], sk.QA_MAX_HANDS_APART, (name, view))
                self.assertLess(max(q['reach'].values()), sk.QA_MAX_REACH, (name, view))
                for act in ('point', 'give'):                         # raised front arm stays attached
                    q = sk.qa_pose(name, view, act, 0, sk.AMOUNTS)
                    self.assertGreaterEqual(q['min_overlap'], sk.QA_MIN_OVERLAP, (name, view, act))
            for ph in (0, sk.PHASES // 2):                            # plate, then hand at the mouth
                bite = sk.qa_pose(name, 'side', 'eat', ph, sk.AMOUNTS)
                self.assertLess(max(bite['reach'].values()), sk.QA_MAX_REACH, (name, ph))
            pick = sk.solve_pose(name, 'side', 'pick', 0, sk.AMOUNTS)
            self.assertGreater(pick['waist'][2], .5)                 # bends forward

    def test_sitting_rests_on_the_seat(self):
        for name in REAL:
            for st in (self.SEAT, (.18, 0., 0., 0.)):
                q = sk.qa_pose(name, 'side', 'idle', 0, 0, ('sit', sk.SETTLE_STEPS), self.seat(name, st))
                self.assertLess(abs(q['seat_gap']), sk.QA_MAX_SEAT_GAP, (name, st))
                self.assertGreaterEqual(q['min_overlap'], sk.QA_MIN_OVERLAP, (name, st, q['joint_overlap']))
        # A child's feet hang from a high seat and stand on a low one.
        v = sk.rig_of('char_std_kid_boy')['views']['side']
        high = sk.solve_pose('char_std_kid_boy', 'side', 'idle', 0, 0, (0, 0), ('sit', 32), self.seat('char_std_kid_boy', (.40, 0, 0, 0)))
        low = sk.solve_pose('char_std_kid_boy', 'side', 'idle', 0, 0, (0, 0), ('sit', 32), self.seat('char_std_kid_boy', (.18, 0, 0, 0)))
        ankle = v['joints']['ankle_near'][1]
        self.assertLess(high['feet']['near'][1][1], ankle - 5)
        self.assertAlmostEqual(low['feet']['near'][1][1], ankle, delta=1.)

    def test_lying_on_the_bed(self):
        for name in REAL:
            seat = self.seat(name, self.BED)
            pose = sk.solve_pose(name, 'side', 'idle', 0, 0, (0, 0), ('sleep', 32), seat)
            self.assertAlmostEqual(pose['pelvis'], -math.pi / 2 + self.BED[3], places=6)
            im = sk.pose_image(name, 'side', 'idle', 0, 0, (0, 0), 'mouth_rest', 'eyes_closed', ('sleep', 32), seat)
            self.assertGreaterEqual(sk.connected(im, pose['neck'][1]), sk.CONNECTED)
            l, t, r, b = im.getbbox()
            self.assertGreater(r - l, b - t)                          # lies across, head inside the canvas
            self.assertGreater(l, 0)

    def test_posture_timeline(self):
        from cartoon.story import choreography as ch
        scene = {'duration': 10.}
        a = {'asset': 'char_std_kid_boy', 'beats': [{'at': 0, 'action': 'idle'}, {'at': .2, 'posture': 'sit', 'seat': 'bed'},
                                                    {'at': .5, 'posture': 'sleep'}, {'at': .8, 'posture': 'stand'}]}
        self.assertEqual(ch.posture_at(a, 1., scene)[:2], ('stand', 0.))
        kind, settle, seat, changing, _ = ch.posture_at(a, 2. + ch.SIT_TIME / 2, scene)
        self.assertEqual((kind, seat, changing), ('sit', 'bed', True))
        self.assertAlmostEqual(settle, .5)
        self.assertEqual(ch.posture_at(a, 4., scene)[:4], ('sit', 1., 'bed', False))
        self.assertEqual(ch.posture_at(a, 7., scene)[:4], ('sleep', 1., 'bed', False))
        # Getting up from sleeping: lie -> sit -> stand, in order.
        self.assertEqual(ch.posture_at(a, 8. + ch.RISE_TIME / 2, scene)[0], 'sleep')
        self.assertEqual(ch.posture_at(a, 8. + ch.RISE_TIME + ch.STAND_TIME / 2, scene)[0], 'sit')
        self.assertEqual(ch.posture_at(a, 9.9, scene)[:2], ('stand', 0.))

    def story(self, actor, props):
        return {'title': 't', 'scenes': [{'background': 'bg_hut_interior', 'duration': 4, 'props': props, 'actors': [actor]}]}

    def posture_errors(self, reg, actor, props):
        return [e for e in reg.preflight(self.story(actor, props))['errors'] if e['code'] == 'invalid_posture']

    def test_preflight_explains_posture_mistakes(self):
        from cartoon.catalog.asset_registry import registry
        from cartoon.skeleton import seating
        reg = registry()
        self.assertEqual(seating.check_art(reg), [])
        chair = {'asset': 'prop_chair', 'id': 'c', 'x': .5, 'y': .94, 'height': .30, 'layer': 'behind'}
        g = seating.geometry(chair, 960, 540)
        sitter = {'asset': 'char_std_kid_boy', 'id': 'kid', 'x': round(g['sit'][0] / 960, 3), 'y': round(g['ground'] / 540, 3),
                  'height': .40, 'facing': 'left', 'character_view': 'side', 'posture': 'sit', 'seat': 'c'}
        self.assertTrue(reg.preflight(self.story(sitter, [chair]))['ready_to_render'])
        bad = {'facing the backrest': dict(facing='right'), 'front view': dict(character_view='front'),
               'no seat prop': dict(seat='missing'), 'away from the seat': dict(x=.1),
               'walking while seated': dict(beats=[{'at': .5, 'action': 'walk', 'end_x': .3}]),
               'sleeping on a chair': dict(posture='sleep'), 'eating is fine but pick is not': dict(action='pick')}
        for why, change in bad.items():
            self.assertTrue(self.posture_errors(reg, {**sitter, **change}, [chair]), why)
        bed = {'asset': 'prop_charpai', 'id': 'b', 'x': .5, 'y': .95, 'height': .20, 'layer': 'behind'}
        g = seating.geometry(bed, 960, 540)
        sleeper = {**sitter, 'x': round(g['sit'][0] / 960, 3), 'y': round(g['ground'] / 540, 3), 'posture': 'sleep', 'seat': 'b'}
        errors = self.posture_errors(reg, sleeper, [bed])          # bed too short for the sleeper
        self.assertTrue(any('short' in e['message'] for e in errors), errors)

    def test_showcase_passes_preflight_and_renders_seated_frames(self):
        from cartoon.scene import render
        story = render.read_story(ROOT / 'scripts' / 'action-library-showcase.json')   # the render's own checks
        scene = dict(story['scenes'][2])
        scene['_speech_activity'] = []
        frames = [render.draw_frame(scene, t, 480, 270) for t in (1., 2.)]
        self.assertNotEqual(frames[0].tobytes(), frames[1].tobytes())     # eating moves the hand



class PropInteraction(unittest.TestCase):
    """V0.5.2a hand props: grip data, automatic hand alignment and depth."""

    GLASS = (('prop_steel_glass', 'lead'),)

    def test_capabilities_and_grips(self):
        from cartoon.skeleton import prop_grip
        for name in REAL:
            caps = sk.rig_of(name)['capabilities']
            self.assertEqual(caps['hold'], ['side', 'front'])
            self.assertEqual(caps['action_views']['drink'], ['side'])
            self.assertEqual(caps['action_views']['phone'], ['side'])
        for pid in ('prop_steel_glass', 'prop_mobile_phone', 'prop_ladle', 'prop_food_thali',
                    'prop_bucket_well', 'prop_old_lantern', 'prop_books_bag'):
            r = prop_grip.approved(pid)
            self.assertIsNotNone(r, pid)
            self.assertEqual(r['sha256'], prop_grip.sha(pid))
            self.assertFalse(r['qa']['problems'], pid)
        self.assertEqual(prop_grip.problems(), [])
        self.assertIsNone(prop_grip.approved('prop_matka'))       # no grip record: cannot be held

    def test_changed_picture_loses_its_grip(self):
        from unittest import mock
        from cartoon.skeleton import prop_grip
        rec = dict(prop_grip.records()['prop_steel_glass'], sha256='0' * 64)
        with mock.patch.object(prop_grip, 'records', return_value={'prop_steel_glass': rec}):
            self.assertIsNone(prop_grip.approved('prop_steel_glass'))
            self.assertTrue(prop_grip.problems())

    def test_estimate_reads_the_grip_from_the_art(self):
        from cartoon.skeleton import prop_grip
        glass = prop_grip.estimate('prop_steel_glass', 'wrap', ('drink',))
        self.assertAlmostEqual(glass['point'][0], .5, delta=.03)
        self.assertTrue(.45 < glass['point'][1] < .65)
        self.assertTrue(glass['upright'])
        self.assertLess(prop_grip.estimate('prop_bucket_well', 'handle', ('carry',))['point'][1], .08)
        self.assertGreater(prop_grip.estimate('prop_food_thali', 'support', ('serve',))['point'][1], .85)
        self.assertEqual(glass['status'], 'draft')

    def test_prop_in_hand_in_sight_and_body_whole(self):
        for name in REAL:
            qa, shots = sk.qa_props(name, ['prop_steel_glass', 'prop_food_thali', 'prop_bucket_well'])
            self.assertFalse(qa['problems'], (name, qa['problems']))
            self.assertGreater(len(shots), 20)

    def contact(self, name, action, phase, hold, use):
        from cartoon.skeleton import prop_grip
        v = sk.view_of(name, 'side')
        size = sk.margin(v, ('stand', 0))[1]
        pose = sk.solve_pose(name, 'side', action, phase, sk.AMOUNTS, (0, 0), ('stand', 0), None, hold)
        pr = sk.held_prop(name, 'side', pose, hold[0][0], hold[0][1], size)
        im, g = prop_grip.scaled(hold[0][0], v['body_height'])
        c = prop_grip.USE_CONTACT[use]
        p = sk.add(pr['socket'], sk.rot((c[0] * im.width - g[0], c[1] * im.height - g[1]), pr['angle']))
        return pose, v, p

    def test_drink_puts_the_rim_at_the_lips_and_phone_at_the_ear(self):
        for name in REAL:
            pose, v, rim = self.contact(name, 'drink', 24, self.GLASS, 'drink')
            J = {k: tuple(p) for k, p in v['joints'].items()}
            lips = sk.anchor_point(pose, v, J, 'mouth', 'near')
            self.assertLess(math.dist(rim, lips) / v['body_height'], .02, name)
            self.assertLess(pose['prop_tilt'], -.5)                  # tipped toward the face
            pose, v, speaker = self.contact(name, 'phone', 0, (('prop_mobile_phone', 'lead'),), 'phone')
            ear = sk.anchor_point(pose, v, J, 'ear', 'near')
            self.assertLess(math.dist(speaker, ear) / v['body_height'], .02, name)
            self.assertEqual(pose['wrist_turn'], {})                 # the hand follows the forearm

    def test_depth_fingers_over_a_glass_bucket_behind_the_fist(self):
        name = 'char_std_kid_boy'
        size = sk.margin(sk.view_of(name, 'side'), ('stand', 0))[1]
        def held(view, pid, hand, action='idle'):
            pose = sk.solve_pose(name, view, action, 0, sk.AMOUNTS, (0, 0), ('stand', 0), None, ((pid, hand),))
            return sk.held_prop(name, view, pose, pid, hand, size)
        glass = held('side', 'prop_steel_glass', 'lead')
        self.assertEqual((glass['slot'], glass['fingers']), (('arm_near', 'after'), ('near',)))
        self.assertEqual(held('side', 'prop_bucket_well', 'lead')['slot'], ('arm_near', 'before'))
        self.assertEqual(held('side', 'prop_food_thali', 'other', 'eat')['slot'], ('torso', 'after'))
        self.assertEqual(held('front', 'prop_food_thali', 'both')['fingers'], ())

    def test_holding_leaves_the_other_arm_and_old_frames_alone(self):
        for name in REAL:
            free = sk.solve_pose(name, 'side', 'walk', 12, sk.AMOUNTS)
            busy = sk.solve_pose(name, 'side', 'walk', 12, sk.AMOUNTS, (0, 0), ('stand', 0), None, self.GLASS)
            self.assertEqual(free['arms']['far'], busy['arms']['far'])
            self.assertNotEqual(free['arms']['near'], busy['arms']['near'])
            a = sk.sprite(name, 'side', 200, 'left', 'talk', 18, sk.AMOUNTS)[0]
            b = sk.sprite(name, 'side', 200, 'left', 'talk', 18, sk.AMOUNTS, (0, 0), 'mouth_rest', None, ('stand', 0), None, ())[0]
            self.assertEqual(a.tobytes(), b.tobytes())

    def held_errors(self, reg, change):
        actor = {'asset': 'char_std_kid_boy', 'id': 'kid', 'x': .4, 'y': .93, 'height': .45, 'facing': 'right',
                 'character_view': 'side', **change}
        story = {'title': 't', 'scenes': [{'background': 'bg_hut_interior', 'duration': 4, 'actors': [actor]}]}
        return [e['message'] for e in reg.preflight(story)['errors'] if e['code'] == 'invalid_prop']

    def test_preflight_explains_prop_mistakes(self):
        from cartoon.catalog.asset_registry import registry
        from cartoon.skeleton import prop_grip
        reg = registry()
        ok = {'glass to drink': dict(action='drink', held_props=[{'asset': 'prop_steel_glass', 'hand': 'lead'}]),
              'eat from a thali': dict(action='eat', held_props=[{'asset': 'prop_food_thali', 'hand': 'other'}]),
              'serve with both hands': dict(action='serve', held_props=[{'asset': 'prop_food_thali', 'hand': 'both'}]),
              'stir with the ladle': dict(action='cook', held_props=[{'asset': 'prop_ladle', 'hand': 'lead'}]),
              'walk with a bag': dict(beats=[{'at': 0, 'action': 'walk', 'end_x': .6}],
                                      held_props=[{'asset': 'prop_books_bag', 'hand': 'lead'}])}
        for why, change in ok.items():
            self.assertEqual(self.held_errors(reg, change), [], why)
        bad = {'no grip': dict(held_props=[{'asset': 'prop_matka', 'hand': 'lead'}]),
               'drink with nothing': dict(action='drink'),
               'phone with a glass': dict(action='phone', held_props=[{'asset': 'prop_steel_glass', 'hand': 'lead'}]),
               'eat with a full hand': dict(action='eat', held_props=[{'asset': 'prop_steel_glass', 'hand': 'lead'}]),
               'glass in both hands': dict(held_props=[{'asset': 'prop_steel_glass', 'hand': 'both'}]),
               'two props in one hand': dict(held_props=[{'asset': 'prop_steel_glass', 'hand': 'lead'},
                                                         {'asset': 'prop_ladle', 'hand': 'lead'}]),
               'unknown hand': dict(held_props=[{'asset': 'prop_steel_glass', 'hand': 'left'}])}
        for why, change in bad.items():
            self.assertTrue(self.held_errors(reg, change), why)
        self.assertTrue(prop_grip.held_issues([{'asset': 'prop_steel_glass', 'hand': 'lead'}], ['idle'], {'sleep'}))

    def test_showcase_passes_the_render_checks_and_moves_the_props(self):
        from cartoon.scene import render
        story = render.read_story(ROOT / 'scripts' / 'prop-interaction-showcase.json')
        for k, times in ((0, (.5, 1.4)), (2, (1., 2.5))):
            scene = dict(story['scenes'][k])
            scene['_speech_activity'] = []
            frames = [render.draw_frame(scene, t, 480, 270) for t in times]
            self.assertNotEqual(frames[0].tobytes(), frames[1].tobytes())


class PropHandoff(unittest.TestCase):
    """V0.5.2b: props picked up, put down and handed over (prop_tracks)."""

    @classmethod
    def setUpClass(cls):
        from cartoon.catalog.asset_registry import registry
        cls.reg = registry()
        cls.raw = json.loads((ROOT / 'scripts' / 'prop-handoff-showcase.json').read_text(encoding='utf-8'))

    def edit(self, k, fn):
        import copy
        s = copy.deepcopy(self.raw['scenes'][k])
        fn(s)
        return s

    @staticmethod
    def actor(s, ident):
        return next(a for a in s['actors'] if a.get('id') == ident)

    def errors(self, scene, code):
        story = {'title': 't', 'scenes': [scene]}
        return [e['message'] for e in self.reg.preflight(story)['errors'] if e['code'] == code]

    def test_showcase_passes_preflight_and_every_contact_meets(self):
        from cartoon.story.prop_tracks import validate_contacts
        rep = self.reg.preflight(self.raw)
        self.assertTrue(rep['ready_to_render'], rep['errors'])
        kinds = set()
        for s in self.raw['scenes']:
            for row in validate_contacts(s, 960, 540, self.reg):
                self.assertLess(row['gap_px'], row['tolerance_px'], row)
                kinds.add((row['source'] == 'ground', row['destination'] == 'ground'))
        self.assertEqual(kinds, {(True, False), (False, False), (False, True)})   # pick up, hand over, put down

    def test_preflight_explains_track_mistakes(self):
        states = lambda s: s['prop_tracks'][0]['states']
        schema = {
            'cannot move by itself': self.edit(3, lambda s: states(s).__setitem__(1, {'at': .52, 'ground': {'x': .6, 'y': .935}})),
            'other hand of the same character': self.edit(1, lambda s: states(s).__setitem__(1, {'at': .67, 'actor': 'dadi', 'hand': 'other'})),
            'needs a give beat': self.edit(1, lambda s: states(s)[1].update(at=.3)),
            'is not fully done; put this change between': self.edit(1, lambda s: states(s)[1].update(at=.53)),
            'remove height': self.edit(1, lambda s: s['prop_tracks'][0].update(height=.1)),
            'no approved grip': self.edit(3, lambda s: s['prop_tracks'][0].update(asset='prop_matka')),
            'in the side view': self.edit(1, lambda s: self.actor(s, 'mohan').update(character_view='front')),
            'only a prop held from below': self.edit(3, lambda s: states(s)[1].update(hand='both')),
        }
        for want, scene in schema.items():
            got = self.errors(scene, 'invalid_prop_track')
            self.assertTrue(any(want in m for m in got), (want, got))
        from unittest import mock
        from cartoon.skeleton import prop_grip
        real = prop_grip.approved
        with mock.patch.object(prop_grip, 'approved', side_effect=lambda p: real(p) and dict(real(p), upright=False)):
            got = self.errors(self.raw['scenes'][3], 'invalid_prop_track')
        self.assertTrue(any('stay upright' in m for m in got), got)

    def test_preflight_measures_reach_and_says_where_to_stand(self):
        states = lambda s: s['prop_tracks'][0]['states']
        contact = {
            'too far apart to hand over; put mohan near x': self.edit(1, lambda s: self.actor(s, 'mohan')['beats'][0].update(end_x=.33)),
            'dadi must face mohan': self.edit(1, lambda s: self.actor(s, 'dadi').update(facing='right')),
            'mohan cannot reach the prop': self.edit(3, lambda s: self.actor(s, 'mohan')['beats'][0].update(end_x=.40)),
            'a long garment does not crouch': self.edit(0, lambda s: states(s)[0]['ground'].update(y=.80)),
        }
        found = {}
        for want, scene in contact.items():
            got = self.errors(scene, 'prop_contact_mismatch')
            self.assertTrue(any(want in m for m in got), (want, got))
            found[want] = got[0]
        # The advice moves the walk's end_x, back to where the showcase stands.
        m = re.search(r'stand mohan near x ([0-9.]+) \(end_x of its walk', found['mohan cannot reach the prop'])
        self.assertIsNotNone(m, found)
        self.assertAlmostEqual(float(m.group(1)), .456, delta=.012)

    def test_one_prop_keeps_its_size_from_hand_to_hand(self):
        from cartoon.skeleton import prop_handoff as ph
        s = self.raw['scenes'][1]
        tr, actors = s['prop_tracks'][0], ph.scene_actors(s)
        self.assertEqual(ph.hold_entry(tr, tr['states'][0], actors, self.reg), ('prop_food_thali', 'both'))
        pid, hand, k = ph.hold_entry(tr, tr['states'][1], actors, self.reg)
        self.assertEqual((pid, hand), ('prop_food_thali', 'other'))
        self.assertAlmostEqual(k * actors['mohan']['height'], actors['dadi']['height'], places=3)

    def test_resting_prop_stands_on_its_spot(self):
        from cartoon.skeleton import prop_handoff as ph
        s = self.raw['scenes'][3]
        tr = s['prop_tracks'][0]
        g = tr['states'][0]['ground']
        im, (left, top), grip = ph.ground_prop(tr, tr['states'][0], s, 960, 540, self.reg)
        self.assertLessEqual(abs(left + im.width / 2 - g['x'] * 960), 1)
        self.assertEqual(top + im.height, round(g['y'] * 540))
        self.assertTrue(left <= grip[0] <= left + im.width and top <= grip[1] < top + .2 * im.height)   # handle on top

    def test_reaching_low_bends_only_new_poses(self):
        from cartoon.skeleton import prop_handoff as ph
        plain = sk.solve_pose('char_std_kid_boy', 'side', 'pick', 0, sk.AMOUNTS)
        self.assertTrue(all(len(leg) == 3 for leg in plain['legs'].values()))       # V0.5.1 pick unchanged
        s = self.raw['scenes'][3]
        x, p, bob = ph.parameters(ph.scene_actors(s)['mohan'], .52 * s['duration'], s, 960, 540, self.reg)
        self.assertEqual((p[4], p[6]), ('pick', sk.AMOUNTS))
        self.assertGreater(p[13][4], 0)                                              # crouches for a bag on the floor
        pose = sk.solve_pose(p[0], p[1], p[4], p[5], p[6], p[7], p[10], p[11], p[12], p[13])
        self.assertTrue(all(len(leg) == 4 for leg in pose['legs'].values()))         # thigh bends out of the pelvis
        hip, knee = pose['legs']['near'][2][:2]
        self.assertLess(hip[1], knee[1] + 1)                                         # hips stay above the knees
        s = self.raw['scenes'][0]
        x, p, bob = ph.parameters(ph.scene_actors(s)['dadi'], .41 * s['duration'], s, 960, 540, self.reg)
        self.assertEqual(p[13][4:] or (0,), (0,))                                    # a sari bends, never crouches
        # A scene without tracks keeps the V0.5.2a parameters (no reach).
        s = self.raw['scenes'][3]
        bare = {k: v for k, v in s.items() if k != 'prop_tracks'}
        x, p, bob = ph.parameters(ph.scene_actors(bare)['mohan'], .52 * s['duration'], bare, 960, 540, self.reg)
        self.assertEqual(len(p), 13)

    def test_showcase_frames_show_the_bag_on_the_ground_then_gone(self):
        from cartoon.scene import render
        story = render.read_story(ROOT / 'scripts' / 'prop-handoff-showcase.json')
        scene = dict(story['scenes'][3])
        scene['_speech_activity'] = []
        bare = {k: v for k, v in scene.items() if k != 'prop_tracks'}
        box = (235, 215, 265, 255)                    # around the bag's ground spot (.52, .935) at 480x270
        before, after = (render.draw_frame(scene, t, 480, 270).crop(box) for t in (1., 7.5))
        empty_before, empty_after = (render.draw_frame(bare, t, 480, 270).crop(box) for t in (1., 7.5))
        self.assertNotEqual(before.tobytes(), empty_before.tobytes())               # resting where the story put it
        self.assertEqual(after.tobytes(), empty_after.tobytes())                    # carried away


if __name__ == '__main__':
    unittest.main()
