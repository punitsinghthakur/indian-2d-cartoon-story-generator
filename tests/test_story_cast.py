import json
import unittest
from copy import deepcopy

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.scene.render import draw_frame, read_story
from cartoon.story.cast import expand, infer
from cartoon.story.choreography import skeleton_parameters
from cartoon.voice.voice_settings import voice_plan


class CastTests(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.path = PROJECT_ROOT / "scripts/cast-family.json"
        self.story = json.loads(self.path.read_text(encoding="utf-8"))
        self.scene = self.story["scenes"][0]

    def test_two_unrelated_casts(self):
        family = read_story(self.path)
        court = read_story(self.path.with_name("cast-court.json"))
        self.assertEqual([len(s["actors"]) for s in family["scenes"]], [2, 3])
        self.assertEqual([a["id"] for a in court["scenes"][0]["actors"]], ["kisan", "raja", "mantri"])
        self.assertFalse({r["asset"] for r in family["_cast_report"]} &
                         {r["asset"] for r in court["_cast_report"]})
        self.assertEqual([r["emotion"] for r in court["_cast_report"]], ["sad", "surprised", "neutral"])

    def test_identity_consistent_and_cast_can_be_replaced(self):
        before = deepcopy(self.story)
        one, two = voice_plan(self.story)
        self.assertEqual(self.story, before)
        self.assertEqual(one[0]["style"], "buzurg")
        self.assertEqual(one[0]["style"], two[1]["style"])
        self.assertEqual((one[0]["emotion"], two[1]["emotion"]), ("sad", "happy"))
        self.story["cast"]["dada"] = "char_teacher_male"
        compiled = expand(self.story, self.reg)
        self.assertIs(expand(compiled, self.reg), compiled)
        for scene in compiled["scenes"]:
            self.assertEqual(scene["actors"][0]["asset"], "char_teacher_male")

    def test_any_number_of_roles_including_silent_extras(self):
        self.story["cast"]["shop"] = "char_shopkeeper"
        self.scene["actors"] = [{"role": role} for role in self.story["cast"]]
        self.scene["actors"].append(dict(asset="char_kid_boy", x=.2, y=.95, height=.45))
        compiled = expand(self.story, self.reg)["scenes"][0]
        self.assertEqual(len(compiled["actors"]), 5)
        self.assertEqual(len(compiled["conversation"]), 4)
        self.assertNotIn("char_kid_boy", compiled["conversation"])

    def test_narrator_and_explicit_voice_selector(self):
        self.scene["speech"] = [dict(speaker="narrator", text="अरे!"),
                                dict(speaker="auto", character="neha", text="बचाओ!")]
        scene = expand(self.story, self.reg)["scenes"][0]
        self.assertEqual([a["id"] for a in scene["actors"]], ["neha"])
        self.assertNotIn("emotion", scene["speech"][0])
        self.assertNotIn("conversation", scene)
        self.assertEqual(scene["speech"][1]["emotion"], "scared")

    def test_silent_addressee_appears_without_dialogue(self):
        self.scene["speech"] = [dict(speaker="bahu", addressed_to="neha", text="अरे, सुनो!")]
        scene = expand(self.story, self.reg)["scenes"][0]
        self.assertEqual(scene["conversation"], ["bahu", "neha"])
        self.assertEqual([a["id"] for a in scene["actors"]], ["bahu", "neha"])

    def test_cast_member_with_limited_expression_still_speaks(self):
        # V0.5.9: village and legacy faces show every emotion; a horror look
        # still has only its neutral face.
        self.story["cast"]["dada"] = "char_mysterious_old_woman"
        report = self.reg.preflight(self.story)
        self.assertTrue(report["ready_to_render"], report["errors"])
        self.assertTrue(report["cast"][0]["limited"])
        self.assertEqual(report["cast"][0]["face"], "neutral")
        self.assertEqual(voice_plan(self.story)[0][0]["emotion"], "sad")

    def test_hindi_cues_and_fallback(self):
        for text, mood in [("मुझे डर लग रहा है।", "scared"), ("बस करो!", "angry"),
                           ("शाबाश!", "happy"), ("सच में?", "surprised"),
                           ("मैं उदास हूँ।", "sad"), ("वाहन आ गया।", "neutral"),
                           ("डरने की कोई बात नहीं।", "neutral")]:
            with self.subTest(text=text):
                self.assertEqual(infer(text, "neutral"), mood)
        self.assertEqual(infer("चलो।", "sad"), "sad")

    def test_explicit_face_and_action_survive_inference(self):
        self.story["cast"]["dada"] = "char_std_grandmother"
        self.scene["actors"] = [dict(role="dada", expression="happy", action="gesture"),
                                dict(role="bahu")]
        scene = expand(self.story, self.reg)["scenes"][0]
        scene["_speech_activity"] = [dict(character="dada", start=0., end=2., emotion="sad",
                                          envelope=[.6] * 50, hz=25)]
        actor = scene["actors"][0]
        params = skeleton_parameters(actor, 1., scene, 320, 800)[2]
        self.assertEqual(params[4], "gesture")
        self.assertEqual(params[9][2], "happy")

    def test_preflight_reports_face_and_missing_art(self):
        report = self.reg.preflight(self.story)
        self.assertTrue(report["ready_to_render"], report["errors"])
        self.assertEqual(report["cast"][0]["face"], "sad")   # V0.5.9: was the painted "concerned" face
        self.story["cast"]["bahu"] = "char_unknown_person"
        errors = self.reg.preflight(self.story)["errors"]
        self.assertIn("unknown_asset", {e["code"] for e in errors})

    def test_bad_role_definitions_and_placements(self):
        for spec in [None, {}, {"asset": "char_king", "gender": "invalid"},
                     {"asset": "char_king", "voice_style": "unknown"}, "bg_village_day"]:
            with self.subTest(spec=spec):
                self.story["cast"]["bahu"] = spec
                self.assertFalse(self.reg.preflight(self.story)["ready_to_render"])
        self.story["cast"]["bahu"] = "char_mother_village"
        for slot in [dict(role="unknown"), dict(role="bahu", asset="char_king"),
                     dict(role="dada"), dict(role="bahu", x=None)]:
            self.scene["actors"] = [dict(role="dada"), slot]
            self.assertFalse(self.reg.preflight(self.story)["ready_to_render"])

    def test_legacy_face_follows_measured_time(self):
        scene = expand(self.story, self.reg)["scenes"][0]
        scene["_speech_activity"] = [dict(character="dada", start=.1, end=2., emotion="sad",
                                          envelope=[.6] * 50, hz=25)]
        before = deepcopy(scene)
        sad = draw_frame(scene, 1., 640, 360)
        self.assertEqual(scene, before)
        scene["_speech_activity"][0]["emotion"] = "neutral"
        self.assertNotEqual(sad.tobytes(), draw_frame(scene, 1., 640, 360).tobytes())

    def test_no_cast_preserves_original_story(self):
        legacy = {"scenes": [{"actors": [], "speech": []}]}
        self.assertIs(expand(legacy, self.reg), legacy)
