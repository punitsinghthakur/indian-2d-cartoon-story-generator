"""Two-person measured interactions: a mover and an explicit stationary observer."""
from pathlib import Path
import unittest

from PIL import ImageChops

from cartoon.catalog.asset_registry import registry
from cartoon.scene.render import draw_frame
from cartoon.story.cast import expand
from cartoon.story.script_planner import plan
from cartoon.story.walk_path import state


class AutoSceneObserverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def planned(self, text, overrides=None):
        story, warnings = plan(text, self.reg, overrides)
        report = self.reg.preflight(story)
        self.assertTrue(report["ready_to_render"], report["errors"])
        return story, warnings

    def test_three_measured_layouts(self):
        source = Path(__file__).parents[1] / "scripts/auto-scene-observer.txt"
        story, warnings = self.planned(source.read_text(encoding="utf-8"))
        self.assertEqual(warnings, [])
        scenes = expand(story, self.reg)["scenes"]
        self.assertEqual(len(scenes), 3)
        for scene in scenes:
            with self.subTest(background=scene["background"]):
                mover, observer = scene["actors"]
                self.assertEqual(scene["camera"], {"shots":[{"at":0,"type":"wide"}]})
                self.assertEqual(observer["action"], "idle")
                self.assertNotIn("walk_path", observer)
                self.assertEqual(observer["character_view"], "front")
                self.assertNotEqual(mover["asset"], observer["asset"])
                d = scene["duration"]
                self.assertNotEqual(state(mover,.08*d,d,832,468)["x"],
                                    state(mover,.38*d,d,832,468)["x"])
        self.assertEqual(scenes[0]["occluders"][0]["actors"], [scenes[0]["actors"][0]["id"]])
        for scene, mode in zip(scenes[1:], ("walk","run")):
            mover = scene["actors"][0]
            self.assertEqual(mover["walk_path"]["turn"]["return"], mode)
            end = state(mover, scene["duration"], scene["duration"], 832,468)
            self.assertAlmostEqual(end["x"], mover["x"])

    def test_tree_only_masks_walker(self):
        story,warnings = self.planned("[जंगल]\nकिसान पेड़ के पीछे से गुज़रा जबकि माँ वहीं खड़ी रही।")
        self.assertEqual(warnings, [])
        scene = expand(story,self.reg)["scenes"][0]
        solo = dict(scene, actors=[scene["actors"][1]], occluders=[])
        # Both compositions have the same observer, but the masked walker
        # disappears and comes back. Compare pixels in the separate observer lane.
        for frac in (.15625,.375,.83):
            a=draw_frame(scene,frac*scene["duration"],416,234).convert("RGB")
            b=draw_frame(solo,frac*scene["duration"],416,234).convert("RGB")
            self.assertIsNone(ImageChops.difference(a.crop((325,100,410,195)),
                                                    b.crop((325,100,410,195))).getbbox())
            if frac == .15625:
                self.assertIsNone(ImageChops.difference(a,b).getbbox())
            elif frac == .375:
                self.assertIsNotNone(ImageChops.difference(a,b).getbbox())

    def test_unsupported_or_ambiguous_requests_keep_default(self):
        for text in (
            "[नदी]\nकिसान पेड़ के पीछे से गुज़रा जबकि माँ वहीं खड़ी रही।",
            "[जंगल]\nकिसान पेड़ के पीछे से गुज़रा जबकि अध्यापक वहीं खड़ा रहा।",
            "[जंगल]\nकिसान पेड़ के पीछे से गुज़रा जबकि माँ दौड़ गई।",
            "[जंगल]\nकिसान पेड़ के पीछे से नहीं गुज़रा जबकि माँ वहीं खड़ी रही।",
            "[जंगल]\nकिसान और माँ पेड़ के पीछे से गुज़रे।",
            "[जंगल]\nकिसान पेड़ के पीछे से गुज़रा जबकि माँ वहीं खड़ी रही और बच्चा बैठ गया।",
            "[जंगल]\nकिसान पेड़ के पीछे से गुज़रा जबकि माँ पानी पीकर वहीं खड़ी रही।",
            "[स्कूल का मैदान]\nबच्चा रुका और मुड़ा और वापस दौड़ गया जबकि शिक्षक वहीं खड़ा रहा।",
        ):
            with self.subTest(text=text):
                s,w=self.planned(text)
                self.assertTrue(any("needs review" in v for v in w),w)
                self.assertTrue(all("minimum_duration" not in sc for sc in s["scenes"]))

    def test_all_grounded_walker_assets_reuse_observer_layout(self):
        from cartoon.skeleton.skeleton_rig import supports_grounded_walk
        text = "[जंगल]\nकिसान पेड़ के पीछे से गुज़रा जबकि माँ वहीं खड़ी रही।"
        for name in self.reg.entries:
            if not supports_grounded_walk(name):
                continue
            with self.subTest(asset=name):
                story, warnings = self.planned(text, {"किसान":{"asset":name,
                    "voice_style":"bachcha" if "kid" in name else "samanya"}})
                self.assertEqual(warnings, [])
                mover, observer = expand(story,self.reg)["scenes"][0]["actors"]
                self.assertEqual(mover["asset"],name)
                self.assertEqual(observer["asset"],"char_maa")

    def test_custom_observer_height_not_overridden(self):
        s,w=self.planned("[जंगल]\nकिसान पेड़ के पीछे से गुज़रा जबकि माँ वहीं खड़ी रही।",
                         {"माँ":{"asset":"char_maa","height":.5}})
        self.assertNotIn("occluders",s["scenes"][0])
        self.assertTrue(any("needs review" in v for v in w))
