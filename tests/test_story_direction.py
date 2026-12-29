import json
import unittest

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.rigs.horror_cast import visibility
from cartoon.story.script_planner import plan
from cartoon.story.walk_path import state


class StoryDirectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def test_shadow_is_not_a_villager(self):
        story, _ = plan("[आँगन]\nपिशाच (साया): वापस जाओ!\nपिशाच ज़ोर से चिल्लाया।", self.reg)
        self.assertEqual(list(story["cast"]), ["पिशाच"])
        self.assertEqual(story["cast"]["पिशाच"]["asset"], "char_shadow_entity")
        self.assertEqual(story["scenes"][0]["actors"][0]["action"], "float")
        self.assertTrue(self.reg.preflight(story)["ready_to_render"])

    def test_night_follows_narration_until_morning(self):
        text = ("[गाँव]\nमोहन: रात में हम क्या करेंगे?\n[जंगल]\nरात होते ही मोहन जंगल में पहुँचा।"
                "\n[कुआँ]\nमोहन कुएँ के पास पहुँचा।\n[गाँव]\nअगली सुबह गाँव में मोहन लौट आया।")
        story, _ = plan(text, self.reg)
        self.assertEqual([s["background"] for s in story["scenes"]],
                         ["bg_village_day", "bg_dark_forest_fog", "bg_abandoned_well_night", "bg_village_day"])

    def test_two_people_follow_the_road(self):
        story, _ = plan("किसान और दुकानदार रास्ते पर चल रहे थे।", self.reg)
        first, second = story["scenes"][0]["actors"]
        for actor in (first, second):
            a, b = [state(actor, t, 4, 960, 540) for t in (.3, 3.7)]
            self.assertGreater(a["x"], b["x"])
            self.assertLess(a["height"], b["height"])
            self.assertEqual(b["action"], "walk")
        self.assertNotEqual(first["walk_path"], second["walk_path"])
        self.assertTrue(self.reg.preflight(story)["ready_to_render"])

    def test_pishach_story_preserves_dialogue_and_stages_the_reveal(self):
        source = PROJECT_ROOT / "scripts/गाँव में पिशाच का साया.txt"
        draft, warnings = plan(source.read_text(encoding="utf-8-sig"), self.reg)
        directed = json.loads(source.with_suffix(".json").read_text(encoding="utf-8"))
        def dialogue(story):
            return [(line["speaker"], line["text"]) for scene in story["scenes"] for line in scene["speech"]]
        self.assertEqual(dialogue(directed), [("narrator", draft["title"])] + dialogue(draft))
        self.assertNotIn("ज़ोर", draft["cast"])
        self.assertEqual(draft["cast"]["पिशाच"], directed["cast"]["पिशाच"])
        for story in (draft, directed):
            result = self.reg.preflight(story)
            self.assertTrue(result["ready_to_render"], result["errors"])
        scenes = directed["scenes"]
        self.assertTrue(any(len([a for a in s["actors"] if "walk_path" in a]) == 3 for s in scenes))
        ghosts = [a for s in scenes for a in s["actors"] if a["role"] == "पिशाच"]
        self.assertEqual(visibility(ghosts[0], 0, 1), 0)
        self.assertEqual(visibility(ghosts[-1], 1, 1), 0)
