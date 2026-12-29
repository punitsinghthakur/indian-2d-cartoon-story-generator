"""Opt-in walking preview. Exercise actual IK targets, routing and preflight."""
import json
from pathlib import Path
import unittest

from cartoon.catalog.asset_registry import registry
from cartoon.skeleton import skeleton_motion as motion, skeleton_rig as rig
from cartoon.story.choreography import skeleton_parameters
from cartoon.story.walk_path import state


class GroundedWalkTests(unittest.TestCase):
    def setUp(self):
        self.story = json.loads((Path(__file__).parents[1] / 'scripts/walk-preview.json').read_text())
        self.scene = self.story['scenes'][0]
        self.actor = self.scene['actors'][0]

    def test_speed_after_acceleration(self):
        def sample(t):
            return state(self.actor, t, 8, 768, 432)
        positions = [sample(t)['distance_heights'] for t in range(1, 8)]
        for a, b in zip(positions, positions[1:]):
            self.assertAlmostEqual(b-a, positions[1]-positions[0])
        self.assertEqual(sample(0)['action'], 'idle')
        self.assertEqual(sample(8)['action'], 'idle')
        self.assertAlmostEqual(sample(8)['x'], .29)

    def test_stance_ankles_stay_planted_through_ik(self):
        for name in ('char_std_man', 'char_std_kid_boy'):
            h = rig.view_of(name, 'side')['body_height']
            cycle = motion.cycle_ratio(motion.GROUND_STRIDE, 1.)
            for i in range(rig.PHASES):
                pose = rig.solve_pose(name, 'side', 'grounded_walk', i, rig.AMOUNTS)
                for side, (src, dst, angle, target, planted) in pose['feet'].items():
                    q = (i/rig.PHASES + (.5 if side == 'near' else 0.)) % 1.
                    if planted:
                        self.assertAlmostEqual((dst[0]-src[0])/h + cycle*q,
                                               motion.GROUND_STRIDE/2, delta=.001)
                        self.assertAlmostEqual(dst[1], target[1], delta=.1)
                        self.assertEqual(angle, 0.)

    def test_separate_pose_cache_key(self):
        for quality, expected in [('grounded', 'grounded_walk'), (None, 'walk')]:
            actor = dict(self.actor, walk_quality=quality)
            actor['_walk_state'] = state(actor, 3., 8, 768, 432)
            _, action, params, _ = skeleton_parameters(actor, 3., self.scene, 160, 768, 432)
            self.assertEqual(action, 'walk')
            self.assertEqual(params[4], expected)

    def test_preflight_rejects_unverified_gaits(self):
        self.story['scenes'] = [self.scene]
        self.assertTrue(registry().preflight(self.story)['ready_to_render'])
        for override in [dict(character_view='front'), dict(asset='char_std_woman'),
                         dict(walk_path=None)]:
            self.scene['actors'] = [dict(self.actor, **override)]
            self.assertFalse(registry().preflight(self.story)['ready_to_render'])

    def test_wardrobe_walks_use_verified_geometry(self):
        reg = registry()
        self.story['scenes'] = [self.scene]
        for name in ('char_kisan', 'char_dada', 'char_pujari', 'char_dukandar',
                     'char_kid_boy_b', 'char_kid_boy_c'):
            with self.subTest(name=name):
                self.actor['asset'] = name
                self.assertTrue(reg.preflight(self.story)['ready_to_render'])
                rig.pose_image(name, 'side', 'grounded_walk', 12, rig.AMOUNTS)
