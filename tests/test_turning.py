"""Turning on a perspective path, including the return and both facings."""
import json
from pathlib import Path
import unittest

from cartoon.catalog.asset_registry import registry
from cartoon.skeleton import skeleton_rig as rig
from cartoon.story.choreography import skeleton_parameters
from cartoon.story.walk_path import state, validate


class TurningTests(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.story = json.loads((Path(__file__).parents[1] / 'scripts/turning-preview.json').read_text())
        self.scene = self.story['scenes'][0]
        self.actor = self.scene['actors'][0]

    def sample(self, actor, fraction):
        return state(actor, fraction*10, 10, 768, 432)

    def test_stationary_pivot_then_reverse(self):
        for scene in self.story['scenes']:
            actor = scene['actors'][0]
            path = validate(actor)
            turn = path['turn']
            for t in (turn['start'], (turn['start']+turn['end'])/2, turn['end']):
                s = self.sample(actor, t)
                for k, expected in zip(('x','y','height'), path['points'][-1]):
                    self.assertAlmostEqual(s[k], expected)
                self.assertEqual(s['amount'], 0.)
            returning = self.sample(actor, (turn['end']+path['end'])/2)
            self.assertEqual(returning['action'], turn['return'])
            self.assertNotEqual(returning['facing'], actor['facing'])
            final = self.sample(actor, 1.)
            self.assertEqual(final['action'], 'idle')
            self.assertEqual(final['facing'], returning['facing'])
            for k in ('x','y','height'):
                self.assertAlmostEqual(final[k], actor[k])

    def test_head_leads_body_and_pose_stays_connected(self):
        turn = self.actor['walk_path']['turn']
        for phase, head, body in ((.02,'side','side'), (.2,'front','side'),
                                  (.4,'front','front'), (.65,'side','front'),
                                  (.9,'side','side')):
            t = turn['start'] + phase*(turn['end']-turn['start'])
            actor = dict(self.actor, _walk_state=self.sample(self.actor, t))
            _, _, params, _ = skeleton_parameters(actor, t*10, self.scene, 260, 768, 432)
            self.assertEqual(params[4], 'pivot')
            self.assertEqual(params[1], body)
            self.assertEqual(rig.pivot_head(params[5]/rig.PHASES), head)
            self.assertTrue(rig.sprite(*params)[0].getbbox())

    def test_running_phase_tracks_return_distance(self):
        scene = self.story['scenes'][1]
        a = scene['actors'][0]
        phases = set()
        for t in (.78,.82,.86,.9):
            actor = dict(a, _walk_state=self.sample(a,t))
            _, action, params, _ = skeleton_parameters(actor,t*10,scene,200,768,432)
            self.assertEqual(action, 'run')
            phases.add(params[5])
        self.assertGreater(len(phases), 2)

    def test_invalid_turns_block_render(self):
        p = self.actor['walk_path']
        for turn in (None, {}, dict(start=.2,end=.2,**{'return':'walk'}),
                     {'start':0,'end':.4,'return':'walk'},
                     {'start':.2,'end':1,'return':'walk'},
                     {'start':.2,'end':.7,'return':'jump'}):
            with self.subTest(turn=turn):
                p['turn'] = turn
                self.assertFalse(self.reg.preflight(self.story)['ready_to_render'])

    def test_incompatible_direction_and_rig(self):
        self.assertTrue(self.reg.preflight(self.story)['ready_to_render'])
        for options in ({'facing':'right'}, {'asset':'char_std_woman'},
                        {'walk_quality':None}, {'character_view':'auto'}):
            self.scene['actors'][0] = dict(self.actor, **options)
            self.assertFalse(self.reg.preflight(self.story)['ready_to_render'])
