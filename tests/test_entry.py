"""Foreground occlusion, door contact and entry timing."""
import json
from pathlib import Path
import unittest

from PIL import ImageChops

from cartoon.catalog.asset_registry import registry
from cartoon.scene import interaction
from cartoon.scene.render import draw_frame
from cartoon.story.walk_path import state


class EntryTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).parents[1] / 'scripts/interaction-entry.json'
        self.story = json.loads(source.read_text())
        self.tree, self.house, _ = self.story['scenes']
        self.walker = self.house['actors'][0]
        self.door = self.house['doorway']
        self.reg = registry()

    def test_valid_story_and_contact(self):
        self.assertTrue(self.reg.preflight(self.story)['ready_to_render'])
        x,y = interaction.latch(self.walker)
        self.assertAlmostEqual(x, 295, delta=2)
        self.assertAlmostEqual(y, 184, delta=2)
        self.assertEqual(self.sample(.51)['amount'], 1.)
        self.assertEqual(self.sample(.51)['action'], 'give')
        self.assertEqual(self.sample(.67)['amount'], 0.)

    def sample(self, u):
        a = self.walker
        ws = state(a, u*9, 9, 832, 468)
        return interaction.entry_state(a, self.door, u*9, 9, 832, 468, ws)

    def test_steps_in_through_open_door(self):
        a,b,c = (self.sample(t) for t in (.69, .79, .95))
        self.assertEqual(b['action'], 'walk')
        for key in ('x','y','height'):
            self.assertGreater(a[key], b[key])
            self.assertGreater(b[key], c[key])
        self.assertEqual(c['action'], 'idle')
        empty = dict(self.house, actors=[])
        del empty['doorway']
        self.assertEqual(draw_frame(empty,8.6,416,234).tobytes(),
                         draw_frame(self.house,8.6,416,234).tobytes())

    def test_foreground_hides_only_listed_actor(self):
        scene = self.tree
        a = scene['actors'][0]
        mask = interaction.mask_for(scene,a,.1,(416,234))
        self.assertIsNone(interaction.mask_for(scene,dict(a,id='other'),.1,(416,234)))
        self.assertEqual(mask.getpixel((55,100)),255)
        self.assertEqual(mask.getpixel((120,100)),0)
        bare = dict(scene,actors=[],occluders=[])
        visible = dict(scene,occluders=[])
        def changes(s,t):
            return ImageChops.difference(draw_frame(s,t,416,234).convert('RGB'),
                                         draw_frame(bare,t,416,234).convert('RGB')).getbbox()
        self.assertTrue(changes(visible,1.25))
        self.assertFalse(changes(scene,1.25))
        self.assertTrue(changes(scene,3.))

    def test_invalid_interactions_are_blocked(self):
        for params in (dict(actor='nobody'), dict(open=[.4,.55]),
                       dict(enter=[.61,.93]), dict(enter=[.8,1.1])):
            with self.subTest(params=params):
                bad = dict(self.house,doorway=dict(self.door,**params))
                self.assertFalse(self.reg.preflight(dict(scenes=[bad]))['ready_to_render'])
        self.walker['walk_path']['points'][-1][0] = .7
        self.assertFalse(self.reg.preflight(self.story)['ready_to_render'])

    def test_rejects_wrong_background_and_bad_masks(self):
        self.house['background'] = 'bg_village_day'
        with self.assertRaises(ValueError):
            interaction.validate(self.house,self.house['actors'])
        for points in ([[0,0],[1,1]], [[0,0],[1,1],[2,0]], [[0,0],[.5,.5],[1,1]]):
            self.tree['occluders'][0]['points'] = points
            with self.assertRaises(ValueError):
                interaction.validate(self.tree,self.tree['actors'])
