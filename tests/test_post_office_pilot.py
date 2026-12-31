import json
import unittest
from pathlib import Path

import numpy as np

from cartoon.catalog.asset_registry import AssetRegistry
from tools.asset_generation import background_drafts as drafts
from cartoon.skeleton import prop_grip
from cartoon.story.pacing import RATE, pace_scene
from cartoon.story.prop_tracks import validate_contacts

ROOT = Path(__file__).resolve().parents[1]


class PostOfficePilotTests(unittest.TestCase):
    def test_pilot_story_and_durable_approved_assets(self):
        registry = AssetRegistry()
        story = json.loads((ROOT / "scripts/ek-chitthi-ka-safar.json").read_text(encoding="utf-8"))
        report = registry.preflight(story)
        self.assertTrue(report["ready_to_render"], report["errors"])
        self.assertEqual(report["summary"]["ready_assets"], 4)
        bg = registry.entry("bg_village_post_office_pilot")
        image = ROOT / "assets" / bg["file"]
        self.assertEqual(drafts.digest(image.read_bytes()), bg["art_sha256"])
        self.assertIsNone(registry.resolve("bg_village_post_office_composed"))
        for name, base in (("char_postman_hari", "char_std_man"), ("char_nirmala", "char_std_woman")):
            self.assertEqual(registry.entry(name)["base"], base)
            self.assertEqual(registry.inspect(name)["status"], "ready")
        self.assertIsNotNone(prop_grip.approved("prop_letter_envelope"))
        # Carry the same envelope after the transfer, rather than making it disappear.
        self.assertEqual(story["scenes"][3]["prop_tracks"][0]["states"][-1]["actor"], "nirmala")
        for scene in story["scenes"][4:]:
            actor = next(a for a in scene["actors"] if a["id"] == "nirmala")
            self.assertEqual(actor["held_props"][0]["asset"], "prop_letter_envelope")

    def test_measured_hindi_speech_extends_scene_without_losing_motion(self):
        story = json.loads((ROOT / "scripts/ek-chitthi-ka-safar.json").read_text(encoding="utf-8"))
        cfg = story["settings"]["pacing"]
        self.assertEqual(cfg["timing"], "auto")
        for index, scene in enumerate(story["scenes"]):
            with self.subTest(scene=index + 1):
                # The actual CI intro was about 4.54 s before trimming.
                # Stress every original slot with longer synthetic speech, too.
                durations = [max(4.54, line["end"] - line["start"] + 1.0)
                             for line in scene["speech"]]
                if scene.get("prop_tracks"):
                    durations[0] = max(durations[0], scene["duration"] + 1.0)
                clips = [(np.ones(round(seconds * RATE), dtype=np.float32) * .1, {})
                         for seconds in durations]
                plan = [{"character": line["speaker"]} for line in scene["speech"]]
                runtime, chunks, report = pace_scene(scene, clips, plan, cfg, 30)
                self.assertGreaterEqual(runtime["duration"], scene["duration"])
                self.assertEqual(runtime["duration"], round(runtime["duration"] * 30) / 30)
                self.assertEqual(len(chunks), len(clips))
                for j, (start, data) in enumerate(chunks):
                    self.assertEqual(len(data), len(clips[j][0]))
                    self.assertLessEqual((start + len(data)) / RATE, runtime["duration"])
                    if j:
                        self.assertGreaterEqual(start, chunks[j-1][0] + len(chunks[j-1][1]))
                for old_actor, actor in zip(scene["actors"], runtime["actors"]):
                    self.assertEqual(actor.get("walk_path"), old_actor.get("walk_path"))
                    self.assertEqual(actor.get("beats"), old_actor.get("beats"))
                self.assertEqual(runtime.get("prop_tracks"), scene.get("prop_tracks"))
                if scene.get("prop_tracks"):
                    self.assertTrue(validate_contacts(runtime, 960, 540))
