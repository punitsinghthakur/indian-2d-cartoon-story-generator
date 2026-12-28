"""V0.6.0: a new Hindi story goes from text to a ready plan without new code,
and the planner rules found while writing it (weather in every outdoor
place, greetings after a name, food that arrives later, narrated feelings)."""
import unittest
from pathlib import Path

from cartoon.catalog.asset_registry import registry
from cartoon.story.script_planner import RULES, plan

ROOT = Path(__file__).resolve().parents[1]


class ReleaseStoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def planned(self, text, overrides=None):
        story, warnings = plan(text, self.reg, overrides)
        report = self.reg.preflight(story)
        self.assertTrue(report["ready_to_render"], report["errors"])
        return story, warnings

    def actor(self, scene, role):
        return next(a for a in scene["actors"] if a["role"] == role)

    def test_release_story_plans_without_new_code(self):
        story, warnings = self.planned((ROOT / "scripts" / "mele-ka-din.txt").read_text(encoding="utf-8"))
        self.assertEqual([s["background"] for s in story["scenes"]],
                         ["bg_village_day", "bg_pakka_house_veranda", "bg_village_well",
                          "bg_village_market", "bg_temple_exterior", "bg_village_night"])
        # V0.6.0 had one note, the village mother's rig has no namaste; since
        # V0.6.1b माँ is a standard look (char_maa) that has one.
        self.assertEqual(warnings, [])

    def test_rain_in_every_outdoor_place(self):
        story, _ = self.planned("[मंदिर]\nमंदिर पहुँचते ही बारिश होने लगी।\nमाँ: जल्दी चलो!")
        # Since V0.6.2 the rain is environment rain under a grey sky.
        self.assertEqual(story["scenes"][0]["environment"], {"rain": .6, "wind": .3, "overcast": .8})
        story, _ = self.planned("[रसोई]\nबाहर बारिश होने लगी।\nमाँ: खिड़की बंद करो।")
        self.assertNotIn("atmosphere", story["scenes"][0])   # indoors: no rain on the kitchen
        self.assertNotIn("environment", story["scenes"][0])
        self.assertIn("bg_temple_exterior", RULES["outdoor"])

    def test_greeting_after_a_name(self):
        story, _ = self.planned("[आँगन]\nबेटा: दादी, प्रणाम!")
        self.assertEqual(story["scenes"][0]["actors"][0]["beats"][0]["action"], "namaste")

    def test_food_arrives_when_eating_starts(self):
        story, _ = self.planned("[मेला]\nबेटा: भैया, दो जलेबी दे दो।\nबेटा जलेबी खाने लगा।")
        beta = story["scenes"][0]["actors"][0]
        self.assertEqual(beta["held_props"], [{"asset": "prop_food_thali", "hand": "other", "from": {"line": 2}}])

    def test_narrated_feeling_stays_on_the_face(self):
        story, _ = self.planned("[मेला]\nवहाँ मुनिया नाम की एक लड़की रो रही थी।\nमुनिया: मेरी माँ खो गई!\n"
                                "बेटा: डरो मत।\nफिर मुनिया मुस्कुराई।\nमुनिया: धन्यवाद, भैया!")
        munia = self.actor(story["scenes"][0], "मुनिया")
        faces = [(b["at"]["line"], b["at"].get("edge", "start"), b["expression"]) for b in munia["beats"]]
        # Sad from the narration on, through her own line; "मुस्कुराई" changes the mood.
        self.assertEqual(faces, [(1, "start", "sad"), (2, "start", "sad"), (2, "end", "sad"),
                                 (4, "start", "happy"), (5, "start", "happy"), (5, "end", "happy")])

    def test_speech_faces_unchanged_without_a_narrated_feeling(self):
        story, _ = self.planned("[मेला]\nबेटी: मेरी माँ खो गई!\nबेटा: डरो मत।")
        self.assertFalse(any("expression" in b for a in story["scenes"][0]["actors"] for b in a.get("beats", [])))

    def test_narrated_fear_on_a_painted_three_quarter_face(self):
        # An authored scared face needs the front or side view, so a painted
        # three-quarter girl keeps her other faces; the story stays renderable.
        text = "[जंगल]\nवहाँ मुनिया नाम की एक लड़की डर गई।\nफिर मुनिया मुस्कुराई।\nमुनिया: अब ठीक है।"
        story, _ = self.planned(text, {"मुनिया": "char_school_girl"})   # लड़की is a standard girl since V0.6.1b
        munia = self.actor(story["scenes"][0], "मुनिया")
        self.assertNotIn("scared", [b["expression"] for b in munia["beats"]])
        self.assertEqual(munia["beats"][-1]["expression"], "happy")
        # The standard girl has a side view, so she shows the fear.
        story, _ = self.planned(text)
        munia = self.actor(story["scenes"][0], "मुनिया")
        self.assertEqual([b["expression"] for b in munia["beats"]][:1], ["scared"])
        self.assertEqual(munia["beats"][-1]["expression"], "happy")


if __name__ == "__main__":
    unittest.main()
