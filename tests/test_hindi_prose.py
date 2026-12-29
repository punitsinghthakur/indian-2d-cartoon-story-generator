import unittest

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.story.script_planner import lines, location, plan


class HindiProseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def test_continuous_story(self):
        text = (PROJECT_ROOT / "scripts/pehli-boond.txt").read_text(encoding="utf-8")
        story, warnings = plan(text, self.reg)
        self.assertEqual(warnings, [])
        self.assertTrue(self.reg.preflight(story)["ready_to_render"])
        field, village = story["scenes"]
        self.assertEqual(field["background"], "bg_farm_field")
        self.assertEqual(village["background"], "bg_village_day")
        self.assertEqual([line["speaker"] for line in field["speech"]],
                         ["narrator", "narrator", "पायल", "दादी", "narrator", "पायल"])
        self.assertEqual(village["speech"][-1]["speaker"], "दादी")
        self.assertEqual([a["role"] for a in village["actors"]], ["पायल", "दादी"])
        for actor in village["actors"]:
            self.assertEqual(actor["beats"][0]["action"], "walk")

    def test_tag_on_either_side_and_unquoted_reply(self):
        text = 'रीना ने धीरे से पूछा, “कहाँ?” ‘यहीं।’ रवि बोला। रीना ने कहा, ठीक है।'
        self.assertEqual(list(lines(text, [])), [("रीना", "कहाँ?"), ("रवि", "यहीं।"), ("रीना", "ठीक है।")])
        self.assertEqual(list(lines('रीना: “नमस्ते!”', [])), [("रीना", "नमस्ते!")])
        self.assertEqual(list(lines('रवि ने कहा कि वह आएगा।', [])), [("narrator", "रवि ने कहा कि वह आएगा।")])

    def test_action_and_speaker_after_narration(self):
        text = (PROJECT_ROOT / "scripts/thanda-paani.txt").read_text(encoding="utf-8")
        story, warnings = plan(text, self.reg)
        self.assertEqual(warnings, [])
        scene, = story["scenes"]
        self.assertEqual([line["speaker"] for line in scene["speech"]],
                         ["narrator", "रोहन", "माँ", "narrator", "रोहन"])
        child, mother = scene["actors"]
        self.assertEqual(child["role"], "रोहन")
        self.assertEqual([beat["action"] for beat in child["beats"]], ["run", "idle", "drink", "idle"])
        self.assertEqual(child["held_props"][0]["asset"], "prop_steel_glass")
        self.assertNotIn("held_props", mother)

    def test_named_listener_stays_in_scene(self):
        story, _ = plan('पायल ने काजल से पूछा, “तुम कैसी हो?”', self.reg)
        self.assertEqual(set(story["cast"]), {"काजल", "पायल"})
        self.assertEqual(story["scenes"][0]["speech"][-1]["speaker"], "पायल")

    def test_unknown_quotation_never_invents_a_speaker(self):
        for text in ('“कौन है?”', 'उसने कहा, “कौन है?”'):
            story, warnings = plan("[गाँव]\n"+text, self.reg)
            self.assertNotIn("cast", story)
            self.assertEqual(story["scenes"][0]["speech"][0]["speaker"], "narrator")
            self.assertTrue(any("quote" in w or "Unclear speaker" in w for w in warnings))

    def test_one_subject_can_continue_to_next_scene(self):
        story, _ = plan('गाँव में दादी बैठी थी। उसने कहा, “चलो।” फिर वह रसोई में गई। उसने पानी पिया।', self.reg)
        village, kitchen = story["scenes"]
        self.assertEqual(village["speech"][-1]["speaker"], "दादी")
        actor, = kitchen["actors"]
        self.assertEqual(actor["role"], "दादी")
        self.assertIn("drink", [b.get("action") for b in actor["beats"]])

    def test_negated_actions_do_not_generate_props_or_poses(self):
        story, _ = plan("गाँव में दादी ने पानी नहीं पिया। दादी बैठी नहीं थी।", self.reg)
        actor, = story["scenes"][0]["actors"]
        self.assertNotIn("held_props", actor)
        self.assertNotIn("posture", actor)
        self.assertNotIn("beats", actor)

    def test_destination_and_dialogue_location(self):
        self.assertEqual(location("रसोई से खेत में पहुँच गई।"), "bg_farm_field")
        story, _ = plan('गाँव में दादी ने पूछा, “खेत कितनी दूर है?”', self.reg)
        self.assertEqual([s["background"] for s in story["scenes"]], ["bg_village_day"])
