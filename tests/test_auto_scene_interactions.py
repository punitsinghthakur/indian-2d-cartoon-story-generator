"""V0.6.10: TXT interaction planning, safe fallback, contact and pacing."""
from copy import deepcopy
from pathlib import Path
import unittest
import unicodedata

import numpy as np
from PIL import ImageChops

from cartoon.catalog.asset_registry import registry
from cartoon.scene import interaction, sfx
from cartoon.scene.render import draw_frame
from cartoon.story.cast import expand
from cartoon.story.pacing import pace_scene, RATE
from cartoon.story.script_planner import plan
from cartoon.story.walk_path import state
from cartoon.skeleton.skeleton_rig import supports_grounded_walk


class AutoSceneInteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()
        cls.source = Path(__file__).parents[1] / "scripts/auto-scene-interaction.txt"

    def planned(self, text, overrides=None):
        story, warnings = plan(text, self.reg, overrides)
        report = self.reg.preflight(story)
        self.assertTrue(report["ready_to_render"], report.get("errors"))
        return story, warnings

    def test_complete_txt_story_and_expanded_ids(self):
        story, warnings = self.planned(self.source.read_text(encoding="utf-8"))
        self.assertEqual(warnings, [])
        tree, turn, door = expand(story, self.reg)["scenes"]
        self.assertEqual(tree["occluders"][0]["actors"], [tree["actors"][0]["id"]])
        self.assertEqual(turn["actors"][0]["walk_path"]["turn"]["return"], "run")
        self.assertEqual(door["doorway"]["actor"], door["actors"][0]["id"])
        self.assertEqual(door["sfx"][0]["at"], door["doorway"]["open"][0])
        self.assertEqual([s["minimum_duration"] for s in (tree, turn, door)], [8,11,9])
        self.assertEqual([s["background"] for s in (tree, turn, door)],
                         ["bg_forest_clearing","bg_village_path","bg_pakka_house_veranda"])

    def test_house_inferred_across_sentences_and_unicode(self):
        text = "किसान ने घर का दरवाज़ा खोला। वह अंदर चला गया।"
        a,_ = self.planned(text)
        b,_ = self.planned(unicodedata.normalize("NFD", text))
        for story in (a,b):
            self.assertEqual(len(story["scenes"]), 1)
            self.assertEqual(story["scenes"][0]["background"], "bg_pakka_house_veranda")
            self.assertIn("doorway", story["scenes"][0])

    def test_all_grounded_rigs_use_data_profiles_and_valid_latch(self):
        names = [name for name in self.reg.entries if supports_grounded_walk(name)]
        self.assertGreaterEqual(len(names),8)
        for asset in names:
            with self.subTest(asset=asset):
                child = "kid_boy" in asset
                story,warnings = self.planned(self.source.read_text(encoding="utf-8"),
                    {"किसान":{"asset":asset,"voice_style":"bachcha" if child else "samanya"}})
                self.assertEqual(warnings, [])
                tree,turn,door = expand(story,self.reg)["scenes"]
                self.assertEqual(tree["actors"][0]["asset"],asset)
                self.assertIn("turn",turn["actors"][0]["walk_path"])
                x,y = interaction.latch(door["actors"][0])
                self.assertAlmostEqual(x,295,delta=.01)
                self.assertTrue(167 <= y <= 211)
                self.assertEqual(door["actors"][0]["height"],.24 if child else .282)

    def test_tree_is_occluded_then_reappears(self):
        story,_ = self.planned("[जंगल]\nकिसान पेड़ के पीछे से निकल गया।")
        scene = expand(story,self.reg)["scenes"][0]
        bare = dict(scene, actors=[], occluders=[])
        visible = dict(scene, occluders=[])
        # Same geometry and raster masking as the verified JSON shot.
        def changes(s,fraction):
            t = scene["duration"]*fraction
            return ImageChops.difference(draw_frame(s,t,416,234).convert("RGB"),
                                         draw_frame(bare,t,416,234).convert("RGB")).getbbox()
        self.assertTrue(changes(visible,.15625))
        self.assertFalse(changes(scene,.15625))
        self.assertTrue(changes(scene,.375))

    def test_turn_walk_and_run_return_to_original_position(self):
        for text,mode in (("किसान रुककर मुड़ा और वापस उसी रास्ते से चला गया।","walk"),
                          ("किसान पगडंडी पर चलते हुए रुका। वह मुड़ा। फिर वापस दौड़ गया।","run")):
            with self.subTest(mode=mode):
                story,_ = self.planned("[पगडंडी]\n"+text)
                scene = expand(story,self.reg)["scenes"][0]
                a = scene["actors"][0]
                turn = a["walk_path"]["turn"]
                self.assertEqual(turn["return"],mode)
                d = scene["duration"]
                self.assertEqual(state(a,.49*d,d,832,468)["action"],"idle")
                result = state(a,.8*d,d,832,468)
                self.assertEqual(result["action"],mode)
                self.assertNotEqual(result["facing"],a["facing"])
                final = state(a,d,d,832,468)
                self.assertAlmostEqual(final["x"],a["x"])
                self.assertAlmostEqual(final["y"],a["y"])

    def test_open_then_enter_with_hand_contact(self):
        story,_ = self.planned("किसान ने घर का दरवाजा खोल दिया और अंदर चला गया।")
        scene = expand(story,self.reg)["scenes"][0]
        actor, door, duration = scene["actors"][0],scene["doorway"],scene["duration"]
        def sample(f):
            t = f*duration
            w = state(actor,t,duration,832,468)
            return interaction.entry_state(actor,door,t,duration,832,468,w)
        self.assertEqual(sample(door["open"][0])["amount"],1.)
        self.assertEqual(sample(.8)["action"],"walk")
        self.assertLess(sample(.95)["height"],sample(.7)["height"])
        empty = dict(scene,actors=[])
        del empty["doorway"]
        self.assertEqual(draw_frame(empty,.96*duration,416,234).tobytes(),
                         draw_frame(scene,.96*duration,416,234).tobytes())

    def test_door_sfx_starts_at_the_open_cue(self):
        story,_ = self.planned("किसान ने घर का दरवाज़ा खोला और अंदर चला गया।")
        scene = expand(story,self.reg)["scenes"][0]
        audio = sfx.mix([scene])
        start = round(scene["doorway"]["open"][0]*scene["duration"]*sfx.RATE)
        self.assertFalse(np.any(audio[:start]))
        self.assertGreater(float(np.max(np.abs(audio[start:]))),.01)

    def test_two_interactions_or_repeated_motion_need_review(self):
        for text in (
            "[जंगल]\nकिसान पेड़ के पीछे से गुज़रा और पेड़ के पीछे से निकल गया।",
            "[जंगल]\nकिसान पेड़ के पीछे से गुज़रा और फिर मुड़ा और वापस चला गया।",
        ):
            with self.subTest(text=text):
                story,warnings = self.planned(text)
                self.assertNotIn("minimum_duration",story["scenes"][0])
                self.assertTrue(any("split the paragraph" in w for w in warnings),warnings)

    def test_incomplete_negated_wrong_place_or_rig_are_not_faked(self):
        cases = [
            ("[जंगल]\nकिसान पेड़ के पीछे से नहीं गुज़रा।","negated"),
            ("[जंगल]\nकिसान पेड़ के पीछे छिप गया।","not recognized"),
            ("[गाँव]\nकिसान पेड़ के पीछे से गुज़रा।","verified tree profile"),
            ("[आँगन]\nकिसान ने दरवाज़ा खोला।","not recognized"),
            ("[अस्पताल]\nकिसान ने दरवाज़ा खोला और अंदर चला गया।","verified door profile"),
            ("[जंगल]\nमाँ पेड़ के पीछे से गुज़री।","no grounded side-walk rig"),
            ("[स्कूल का मैदान]\nकिसान पेड़ के पीछे से गुज़रा।","verified tree profile"),
            ("[पगडंडी]\nकिसान रुका और मुड़ा।","not recognized"),
        ]
        for text,reason in cases:
            with self.subTest(text=text):
                s,w = self.planned(text)
                self.assertTrue(any(reason in x for x in w),w)
                self.assertTrue(all("minimum_duration" not in v for v in s["scenes"]))

    def test_unresolved_group_or_wrong_subject_warns(self):
        for text in [
            "[जंगल]\nकिसान और बिट्टू पेड़ के पीछे से गुज़रे।",
            "[जंगल]\nकिसान को देखकर वह पेड़ के पीछे से गुज़रा।",
            "किसान ने घर का दरवाज़ा खोला और बिट्टू अंदर गया।",
            "[जंगल]\nकिसान और माँ पेड़ के पीछे से गुज़रे।",
        ]:
            with self.subTest(text=text):
                story,warnings = self.planned(text)
                self.assertTrue(any("needs review" in w for w in warnings),warnings)
                self.assertNotIn("minimum_duration",story["scenes"][0])

    def test_dialogue_is_not_a_narrated_action(self):
        story,warnings = self.planned("[आँगन]\nकिसान: मैंने दरवाज़ा खोला और अंदर चला गया।")
        self.assertNotIn("doorway",story["scenes"][0])
        self.assertFalse(any("automatic door interaction" in w for w in warnings))

    def test_custom_height_and_other_actions_are_not_overwritten(self):
        story,warnings = self.planned("[जंगल]\nकिसान पेड़ के पीछे से गुज़रा。",
                                      {"किसान":{"asset":"char_kisan","height":.5}})
        self.assertNotIn("occluders",story["scenes"][0])
        self.assertTrue(any("conflicts" in w for w in warnings))
        s,w = self.planned("[जंगल]\nकिसान पेड़ के पीछे से गुज़रा और पानी पिया।")
        self.assertNotIn("occluders",s["scenes"][0])
        self.assertTrue(any("conflicts" in x for x in w))

    def test_auto_pacing_does_not_shrink_action_below_floor(self):
        story,_ = self.planned("किसान ने घर का दरवाज़ा खोला और अंदर चला गया।")
        scene = expand(story,self.reg)["scenes"][0]
        def paced(seconds, cfg):
            clips = [(np.ones(round(seconds*RATE), dtype=np.float32)*.1,{})]
            return pace_scene(scene,clips,[{"character":"narrator"}],cfg,24)[0]
        self.assertEqual(paced(.5,{"timing":"auto"})["duration"],9)
        self.assertGreater(paced(10,{"timing":"auto"})["duration"],10)
        self.assertEqual(paced(.5,{"timing":"fixed"})["duration"],scene["duration"])

    def test_preflight_rejects_invalid_duration_floor(self):
        story,_ = self.planned("किसान ने घर का दरवाज़ा खोला और अंदर चला गया।")
        for value in (True,0,121,10,"9",None,float("nan")):
            s=deepcopy(story)
            s["scenes"][0]["minimum_duration"] = value
            with self.subTest(value=value):
                self.assertFalse(self.reg.preflight(s)["ready_to_render"])

    def test_expanded_coverage_story_and_all_grounded_rigs(self):
        source = self.source.with_name("auto-scene-coverage.txt").read_text(encoding="utf-8")
        expected = ["bg_dark_forest_fog", "bg_river_bank", "bg_village_day",
                    "bg_village_market", "bg_school_playground", "bg_village_night"]
        for asset in (name for name in self.reg.entries if supports_grounded_walk(name)):
            with self.subTest(asset=asset):
                style = "bachcha" if "kid" in asset else "samanya"
                overrides = {name:{"asset":asset,"voice_style":style} for name in ("किसान", "बच्चा")}
                story, warnings = self.planned(source, overrides)
                self.assertEqual(warnings, [])
                scenes = expand(story, self.reg)["scenes"]
                self.assertEqual([s["background"] for s in scenes], expected)
                for n, scene in enumerate(scenes):
                    actor = scene["actors"][0]
                    self.assertEqual(actor["asset"], asset)
                    self.assertEqual(actor["walk_quality"], "grounded")
                    self.assertGreaterEqual(scene["duration"], 8 if n < 2 else 11)
                    if n < 2:
                        self.assertEqual(scene["occluders"][0]["actors"], [actor["id"]])
                    else:
                        d = scene["duration"]
                        self.assertEqual(state(actor,.49*d,d,832,468)["action"], "idle")
                        returned = state(actor,d,d,832,468)
                        self.assertAlmostEqual(returned["x"], actor["x"])
                        self.assertAlmostEqual(returned["y"], actor["y"])

    def test_night_is_time_cue_not_relocation_for_measured_forest(self):
        for text in (
            "[जंगल]\nरात में किसान पेड़ के पीछे से गुज़रा।",
            "[डरावना जंगल]\nकिसान पेड़ के पीछे से गुज़रा।",
            "रात में जंगल में किसान पेड़ के पीछे से गुज़रा।",
        ):
            with self.subTest(text=text):
                story,warnings = self.planned(text)
                self.assertEqual(warnings,[])
                self.assertEqual(story["scenes"][0]["background"],"bg_dark_forest_fog")
                self.assertIn("occluders",story["scenes"][0])
        # An actual named location still wins, rather than inheriting a forest mask.
        story,warnings=self.planned("[जंगल]\nरात में किसान गाँव में पेड़ के पीछे से गुज़रा।")
        self.assertEqual(story["scenes"][0]["background"],"bg_village_night")
        self.assertNotIn("occluders",story["scenes"][0])
        self.assertTrue(any("needs review" in w for w in warnings))

    def test_new_tree_masks_hide_actor_then_reveal(self):
        for heading in ("डरावना जंगल", "नदी"):
            with self.subTest(heading=heading):
                story,warnings=self.planned(f"[{heading}]\nकिसान पेड़ के पीछे से निकल गया।")
                self.assertEqual(warnings,[])
                scene=expand(story,self.reg)["scenes"][0]
                bare=dict(scene,actors=[],occluders=[])
                visible=dict(scene,occluders=[])
                def changes(s,f):
                    t=f*scene["duration"]
                    return ImageChops.difference(draw_frame(s,t,416,234).convert("RGB"),
                                                 draw_frame(bare,t,416,234).convert("RGB")).getbbox()
                hidden=.15625 if heading=="डरावना जंगल" else .19
                self.assertTrue(changes(visible,hidden))
                self.assertFalse(changes(scene,hidden))
                self.assertTrue(changes(scene,.83))
