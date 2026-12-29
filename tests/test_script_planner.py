import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.scene.render import main, read_story, _room_crop
from cartoon.story.cast import expand
from cartoon.story.choreography import skeleton_parameters
from cartoon.story.script_planner import check_video, plan, prepare
from cartoon.voice.voice_settings import voice_plan


class ScriptPlannerTests(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.sample = PROJECT_ROOT / "scripts/first-rain.txt"

    def test_hut_charpai_and_dialogue_framing(self):
        text = (PROJECT_ROOT / "scripts/badal-wala-din.txt").read_text(encoding="utf-8")
        story, _ = plan(text, self.reg)
        field, hut = story["scenes"][-2:]
        self.assertTrue(field["camera"]["cuts"])
        self.assertEqual(hut["props"][0]["asset"], "prop_charpai")
        self.assertEqual(hut["actors"][0]["seat"], hut["props"][0]["id"])
        left, top, size = _room_crop(hut)
        self.assertLess(left+size, .66)
        self.assertLessEqual(top+size, 1.)
        self.assertIsNone(_room_crop(dict(hut, props=[])))
        self.assertIsNone(_room_crop(dict(hut, props=[{"asset": "prop_chair"}])))
        self.assertIsNone(_room_crop(dict(hut, background="bg_village_day")))

    def test_example_preserves_speakers_across_locations(self):
        text = self.sample.read_text(encoding="utf-8")
        story, warnings = plan(text, self.reg)
        self.assertEqual(warnings, [])
        self.assertEqual(plan(text, self.reg)[0], story)
        self.assertEqual(story["title"], "पहली बारिश")
        farm, village = story["scenes"]
        self.assertEqual(farm["background"], "bg_farm_field")
        self.assertEqual(village["environment"], {"rain":.6, "wind":.3, "overcast":.8})   # V0.6.2: grey rain sky
        self.assertEqual(farm["actors"][0]["beats"][0], {"at":{"line":2}, "action":"gesture"})
        self.assertEqual(farm["speech"][1]["emotion"], "surprised")
        self.assertEqual(village["actors"][-1]["beats"][0]["action"], "nod")
        self.assertEqual([l["character"] for l in voice_plan(story)[0]], ["narrator", "किसान", "बेटी"])
        self.assertTrue(self.reg.preflight(story)["ready_to_render"])

    def test_prose_and_multiple_quotes_in_one_paragraph(self):
        text = 'दरबार में राजा ने पूछा, “कहाँ?” मंत्री ने कहा, "यहीं।"। फिर जंगल में कोहरा छा गया।'
        story, _ = plan(text, self.reg)
        court, forest = story["scenes"]
        self.assertEqual([l["speaker"] for l in court["speech"]], ["narrator","राजा","मंत्री"])
        self.assertEqual(court["speech"][2]["text"], "यहीं।")
        self.assertEqual(forest["background"], "bg_forest_clearing")
        self.assertEqual(forest["atmosphere"]["weather"], "fog")
        self.assertNotIn("mode", forest["camera"])

    def test_named_roles_and_explicit_override(self):
        text = "[कक्षा]\nरीना (शिक्षिका): वाह, शाबाश!\nरवि (छात्र): जी मैडम।\n\nरीना: ठीक है।"
        story, warnings = plan(text, self.reg)
        self.assertEqual(warnings, [])
        self.assertEqual(story["cast"]["रीना"]["asset"], "char_std_woman")
        self.assertEqual(story["scenes"][1]["actors"][0]["role"], "रीना")
        self.assertEqual(story["scenes"][1]["background"], "bg_school_classroom")
        custom, _ = plan(text, self.reg, {"रवि":"char_kid_boy"})
        self.assertEqual(custom["cast"]["रवि"]["asset"], "char_kid_boy")

    def test_narration_only_no_fabricated_actor_or_dialogue(self):
        story, warnings = plan("सूरज निकल आया।", self.reg)
        self.assertNotIn("cast", story)
        self.assertTrue(warnings)
        self.assertEqual(story["scenes"][0]["actors"], [])
        self.assertEqual(voice_plan(story)[0][0]["character"], "narrator")

    def test_introductions_bind_names_without_duplicating_the_actor(self):
        story, warnings = plan("गाँव में रीना नाम की एक लड़की रहती थी। किसान का नाम रामू था। "
                               "रीना बोली, “नमस्ते!” किसान ने कहा, “खुश रहो।”", self.reg)
        self.assertEqual(warnings, [])
        self.assertEqual(list(story["cast"]), ["रीना", "रामू"])
        self.assertEqual(story["cast"]["रीना"]["asset"], "char_std_girl")
        self.assertEqual(story["scenes"][0]["speech"][-1]["speaker"], "रामू")

    def test_two_pupils_no_extra_role(self):
        story, warnings = plan("कक्षा में रवि नाम का एक छात्र था। अमन नाम का एक छात्र भी था।", self.reg)
        self.assertEqual(list(story["cast"]), ["रवि", "अमन"])
        self.assertIn("share artwork", str(warnings))

    def test_unknown_name_blocks_render_and_leaves_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"story.txt"
            src.write_text("रीना: नमस्ते।", encoding="utf-8-sig")
            out = Path(tmp)/"result.mp4"
            with self.assertRaisesRegex(ValueError, "Resolve script"):
                prepare(src, out, self.reg)
            report = json.loads(out.with_suffix(".plan.json").read_text(encoding="utf-8"))
            self.assertIn("रीना", str(report["warnings"]))
            self.assertFalse(report["preflight"]["ready_to_render"])
            cast = Path(tmp)/"roles.json"
            cast.write_text('{"रीना":"char_school_girl"}', encoding="utf-8")
            path = prepare(src, out, self.reg, cast)
            self.assertEqual(read_story(path)["scenes"][0]["actors"][0]["id"], "रीना")

    def test_silent_listener_and_fallback_action(self):
        # An artwork without a gesture (the V0.6.1b दादा look has one).
        story, warnings = plan("गाँव में दादी ने सिर हिलाया।\nदादा: क्या हुआ?", self.reg, {"दादा": "char_grandfather"})
        actors = story["scenes"][0]["actors"]
        self.assertEqual(actors[0]["beats"][0]["action"], "nod")
        self.assertNotIn("beats", actors[1])
        self.assertIn("gesture unavailable", str(warnings))

    def test_entrance_and_namaste_follow_narration(self):
        story, _ = plan("गाँव में बेटा दौड़कर आया। बेटा ने नमस्ते की।", self.reg)
        self.assertTrue(self.reg.preflight(story)["ready_to_render"])
        scene = expand(story, self.reg)["scenes"][0]
        actor = scene["actors"][0]
        times = [(row["start"]+row["end"])/2 for row in scene["speech"]]
        run, greeting = [skeleton_parameters(actor, t, scene, 240, 640) for t in times]
        self.assertEqual([run[1], greeting[1]], ["run", "namaste"])
        self.assertLess(actor["x"], run[0])
        self.assertLess(run[0], greeting[0])

    def test_narrated_action_only_for_subject(self):
        story, _ = plan("किसान के पास बेटी ने सिर हिलाया।", self.reg)
        farmer, girl = story["scenes"][0]["actors"]
        self.assertNotIn("beats", farmer)
        self.assertEqual(girl["beats"][0]["action"], "nod")

    def test_long_paragraph_has_bounded_ordered_scenes(self):
        story, _ = plan("सूरज निकल आया। " * 100, self.reg)
        self.assertGreater(len(story["scenes"]), 1)
        self.assertEqual(sum(len(s["speech"]) for s in story["scenes"]), 100)
        for s in story["scenes"]:
            self.assertLessEqual(s["duration"], 120)
            self.assertLess(s["speech"][-1]["end"], s["duration"])

    def test_bad_input(self):
        for text in ("", "# सिर्फ शीर्षक", "किसान:", "रीना (बेटी): हाँ\nरीना (माँ): नहीं"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                plan(text, self.reg)

    def test_plan_only_does_not_call_tts(self):
        with tempfile.TemporaryDirectory() as tmp, patch("cartoon.scene.render.render") as render:
            out = Path(tmp)/"movie.mp4"
            main([str(self.sample), "--output", str(out), "--plan-only"])
            render.assert_not_called()
            self.assertFalse(out.exists())
            self.assertEqual(len(read_story(out.with_suffix(".story.json"))["scenes"]), 2)

    def test_check_video_rejects_missing_or_drifting_audio(self):
        video = dict(codec_type="video", width=640, height=360, nb_frames="60", duration="2")
        for streams in ([video], [video, dict(codec_type="audio", duration="1")], []):
            with patch("subprocess.check_output", return_value=json.dumps(dict(streams=streams))):
                with self.assertRaises(ValueError):
                    check_video(Path("movie.mp4"), 640, 360, 30, True)
