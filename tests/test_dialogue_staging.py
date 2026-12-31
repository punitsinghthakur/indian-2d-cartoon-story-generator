"""V0.6.16: shared front shot, speaker gating, and data-only cast expansion."""
import hashlib
import json
from copy import deepcopy
from pathlib import Path
import unittest

from cartoon.catalog.asset_registry import registry
from cartoon.story.cast import expand
from cartoon.story.choreography import beat_pose, skeleton_parameters
from cartoon.story.conversation import direct
from cartoon.story.dialogue_staging import stage_scene
from cartoon.story.script_planner import plan

ROOT = Path(__file__).resolve().parents[1]
STORY = ROOT / "scripts/ramu-aur-rahasyamayi-chor-bazaar.json"
NEW = ("char_mohan_farmer", "char_gopal_villager", "char_panchayat_chief",
       "char_blacksmith", "char_carpenter", "char_schoolmaster", "char_young_trader",
       "char_village_guard", "char_potter_woman", "char_village_teacher",
       "char_flower_seller", "char_elder_leela", "char_boy_balu",
       "char_boy_chintu", "char_girl_meena")


class DialogueStagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()
        cls.story = json.loads(STORY.read_text(encoding="utf-8"))
        cls.expanded = expand(cls.story, cls.reg)

    def test_old_authored_story_and_action_scenes_are_unchanged(self):
        old = deepcopy(self.story)
        old["settings"].pop("dialogueStaging")
        self.assertEqual(expand(old, self.reg), old)
        for i in (11, 31, 34, 43):
            self.assertEqual(self.expanded["scenes"][i], self.story["scenes"][i])
        self.assertFalse(stage_scene(deepcopy(self.story["scenes"][34]), self.reg))

    def test_panchayat_full_group_distinct_and_idempotent(self):
        scene = self.expanded["scenes"][48]
        self.assertTrue(scene["_front_dialogue"])
        self.assertEqual(scene["camera"], {"shots": [{"at": 0, "type": "wide"}]})
        self.assertEqual(len({a["asset"] for a in scene["actors"]}), 5)
        self.assertEqual([a["character_view"] for a in scene["actors"]], ["front"]*5)
        self.assertEqual(len(scene["conversation"]), 5)
        self.assertGreaterEqual(min(a["x"] for a in scene["actors"]), .18)
        self.assertLessEqual(max(a["x"] for a in scene["actors"]), .82)
        self.assertEqual(expand(self.expanded, self.reg), self.expanded)
        self.assertTrue(self.reg.preflight(self.story)["ready_to_render"])

    def test_only_active_speaker_talks_and_listeners_look_to_him(self):
        scene = deepcopy(self.expanded["scenes"][48])
        scene["_speech_activity"] = [
            {"character": "gopal", "start": 1., "end": 4., "envelope": [.8]*75, "hz":25,
             "text": scene["speech"][0]["text"]},
            {"character": "ramu", "start": 4.25, "end": 8., "envelope": [.8]*94, "hz":25,
             "text": scene["speech"][1]["text"]},
        ]
        for t, who in ((2., "gopal"), (5., "ramu"), (4.1, None)):
            cues = direct(scene, scene["actors"], t)
            for actor in scene["actors"]:
                a = {**actor, "_attention": cues.get(actor["id"], (0., 0., 0.))}
                params = skeleton_parameters(a, t, scene, 300, 1280)[2]
                if a["id"] == who:
                    self.assertEqual(params[4], "talk")
                else:
                    self.assertEqual(params[4], "idle")
                    self.assertIn(params[8], ("mouth_rest", "mouth_closed"))
            if who:
                self.assertGreater(cues["mohan"][0], 0.)

    def test_new_looks_all_ready_distinct_and_data_only(self):
        hashes = set()
        for name in NEW:
            e = self.reg.entry(name)
            self.assertEqual(self.reg.inspect(name)["status"], "ready", name)
            self.assertEqual(e["renderer"], "skeleton_rig")
            self.assertEqual(e["actions"], self.reg.entry(e["base"])["actions"])
            self.assertEqual(e["look"], json.loads((ROOT/"asset_requests"/"character_looks"/(name+".json")).read_text()))
            hashes.add(hashlib.sha256(self.reg.safe_path(e["file"]).read_bytes()).hexdigest())
        self.assertEqual(len(hashes), len(NEW))

    def test_new_txt_default_and_more_than_two_alternates(self):
        text = "\n".join(f"{name} (आदमी): हाँ, ठीक है।" for name in ("मोहन", "राघव", "गोपाल", "श्याम", "राम"))
        story, _ = plan(text, self.reg)
        self.assertEqual(story["settings"]["dialogueStaging"], "front")
        self.assertEqual(len({c["asset"] for c in story["cast"].values()}), len(story["cast"]))


if __name__ == "__main__":
    unittest.main()
