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

    def test_group_shots_include_listeners_and_workers(self):
        from cartoon.scene import camera
        for count, text in [
            (2, "मोहन: क्या हुआ?\nराघव: कुछ नहीं।"),
            (4, "मोहन: क्या हुआ?\nराघव: कुछ नहीं।\nमीरा: सच में?\nकमला: हाँ।"),
            (2, "[रसोई]\nमाँ खाना बना रही थी और दादी ने खाना परोसा।"),
            (2, "[रास्ते में]\nकिसान और बेटा रास्ते पर चल रहे थे।"),
        ]:
            with self.subTest(text=text):
                story, _ = plan(text, self.reg)
                self.assertTrue(self.reg.preflight(story)["ready_to_render"])
                scene, = expand(story, self.reg)["scenes"]
                self.assertEqual(len(scene["actors"]), count)
                self.assertEqual(scene["camera"], {"shots":[{"at":0, "type":"wide"}]})
                scene["_speech_activity"] = [dict(line, character=line["speaker"])
                                             for line in scene["speech"]]
                for t in range(int(scene["duration"] * 24)):
                    self.assertEqual(camera.frame(scene, t/24, {}), camera.WIDE)
                if "मोहन:" in text:
                    left, right = scene["actors"][0], scene["actors"][-1]
                    self.assertEqual((left["facing"], right["facing"]), ("right", "left"))
                    self.assertEqual((left["character_view"], right["character_view"]), ("front", "front"))
                if "रास्ते" in text:
                    for actor in scene["actors"]:
                        self.assertEqual(actor["walk_quality"], "grounded")

    def test_single_speaker_keeps_camera(self):
        story, _ = plan("मोहन: मुझे तुम्हारी बात समझ में आ गई।", self.reg)
        self.assertEqual(story["scenes"][0]["camera"], {"mode":"auto", "cuts":True})

    def test_hut_charpai_and_dialogue_framing(self):
        text = (PROJECT_ROOT / "scripts/badal-wala-din.txt").read_text(encoding="utf-8")
        story, _ = plan(text, self.reg)
        field, hut = story["scenes"][-2:]
        self.assertEqual(field["camera"], {"shots":[{"at":0, "type":"wide"}]})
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

    def test_plain_name_gets_reviewable_cast_and_accepts_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"story.txt"
            src.write_text("रीना: नमस्ते।", encoding="utf-8-sig")
            out = Path(tmp)/"result.mp4"
            prepare(src, out, self.reg)
            report = json.loads(out.with_suffix(".plan.json").read_text(encoding="utf-8"))
            self.assertIn("रीना", str(report["warnings"]))
            self.assertTrue(report["preflight"]["ready_to_render"])
            cast = Path(tmp)/"roles.json"
            cast.write_text('{"रीना":"char_school_girl"}', encoding="utf-8")
            path = prepare(src, out, self.reg, cast)
            actor = read_story(path)["scenes"][0]["actors"][0]
            self.assertEqual((actor["id"], actor["asset"]), ("रीना", "char_school_girl"))

    def test_missing_asset_still_blocks_render(self):
        story, _ = plan("char_nonexistent: नमस्ते।", self.reg)
        self.assertFalse(self.reg.preflight(story)["ready_to_render"])

    def test_estimated_names_keep_look_and_voice_across_scenes(self):
        text = (PROJECT_ROOT / "scripts/chabi-ka-raaz.txt").read_text(encoding="utf-8")
        story, warnings = plan(text, self.reg)
        self.assertEqual(len(warnings), 4)
        self.assertEqual(len({s["asset"] for s in story["cast"].values()}), 4)
        self.assertEqual(plan(text, self.reg)[0], story)
        rows = voice_plan(story, engine="kokoro")
        self.assertEqual([[r["speaker"] for r in scene] for scene in rows],
                         [["hf_alpha", "hf_beta"], ["hm_omega", "hm_psi"], ["hf_alpha", "hf_beta"]])
        indic = voice_plan(story, engine="indictts")
        self.assertTrue(all(not r["speaker"] for scene in indic for r in scene))
        self.assertEqual(indic[0][1]["voiceVariant"], indic[2][1]["voiceVariant"])
        self.assertNotIn("voiceVariant", indic[0][0])

    def test_later_role_reserves_look_and_voice(self):
        text = "[गाँव]\nनैना: नमस्ते।\nरीना: हाँ।\nचाची: बोलो।"
        story, _ = plan(text, self.reg)
        self.assertEqual(story["cast"]["चाची"]["asset"], "char_chachi")
        self.assertEqual(story["cast"]["रीना"]["asset"], "char_sabziwali")
        story["settings"]["voiceProfiles"] = {"चाची": {"speaker": "hf_alpha"}}
        rows = voice_plan(story, engine="kokoro")[0]
        self.assertEqual(rows[0]["speaker"], "hf_beta")
        self.assertEqual(rows[2]["speaker"], "hf_alpha")
        self.assertNotIn("voiceVariant", rows[2])
        self.assertIn("voiceVariant", rows[1])
        story["settings"]["autoVoices"] = False
        self.assertIsNone(voice_plan(story, engine="kokoro")[0][0]["speaker"])

    def test_narrator_keeps_the_default_voice(self):
        story, _ = plan("[गाँव]\nरमेश: हाँ।\nरात हो गई।", self.reg)
        rows = [row for scene in voice_plan(story, channel={}, engine="kokoro") for row in scene]
        self.assertEqual(rows[0]["speaker"], "hm_psi")
        self.assertIsNone(rows[1]["speaker"])
        self.assertNotIn("voiceVariant", rows[1])

    def test_new_names_use_dialogue_cues_and_keep_recorded_audio(self):
        story, _ = plan("[गाँव]\nअक्ष: मैं जा रही हूँ।\nकिरण: मैं भी जाऊँगा।\nबहू: अच्छा।", self.reg)
        self.assertEqual(story["cast"]["अक्ष"]["asset"], "char_chachi")
        self.assertEqual(story["cast"]["किरण"]["asset"], "char_std_man")
        story["scenes"][0]["speech"][0]["audio"] = "spoken.wav"
        rows = voice_plan(story, engine="kokoro")[0]
        self.assertIsNone(rows[0]["speaker"])
        self.assertEqual(rows[2]["speaker"], "hf_alpha")

    def test_more_roles_than_looks_warns(self):
        # Exhaust the current data-driven wardrobe, instead of assuming the
        # old hard-coded three-boy library.
        capacity = 1 + sum(e.get("base") == "char_std_kid_boy"
                           and e.get("status") == "approved" for e in self.reg.entries.values())
        names = [f"बालक{n}" for n in range(capacity+1)]
        text = "[गाँव]\n" + "\n".join(f"{n} (लड़का): आओ।" for n in names)
        story, warnings = plan(text, self.reg)
        self.assertEqual(len(story["cast"]), capacity+1)
        self.assertTrue(any("No distinct look" in w for w in warnings))

    def test_named_family_in_narration_without_dialogue(self):
        text = ("[गाँव]\nसीमा अपने पति रमेश और सास कमला के साथ रहती थी। "
                "रमेश अपने दोस्त सुरेश से मिलने गया।")
        story, _ = plan(text, self.reg)
        self.assertEqual(list(story["cast"]), ["सीमा", "रमेश", "कमला", "सुरेश"])
        self.assertEqual(story["cast"]["कमला"]["asset"], "char_std_grandmother")
        self.assertEqual(len({s["asset"] for s in story["cast"].values()}), 4)
        self.assertTrue(self.reg.preflight(story)["ready_to_render"])
        story, _ = plan("रिया और माया स्टेशन पर मिलीं।", self.reg)
        self.assertEqual(list(story["cast"]), ["रिया", "माया"])
        story, _ = plan("पति घर से बाहर गया। दीपक जला।", self.reg)
        self.assertEqual(list(story["cast"]), ["पति"])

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
