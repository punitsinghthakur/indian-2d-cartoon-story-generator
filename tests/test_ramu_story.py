"""Directed Ramu story acceptance: reviewed AI art, reusable rigs and speech pacing."""
import hashlib
import json
from pathlib import Path
import unittest

import numpy as np

from cartoon.catalog.asset_registry import registry
from cartoon.skeleton import prop_grip
from cartoon.story.pacing import RATE, pace_scene
from cartoon.story.script_planner import location

ROOT = Path(__file__).resolve().parents[1]
STORY = ROOT / "scripts/ramu-aur-rahasyamayi-chor-bazaar.json"
AI_BACKGROUNDS = {
    "bg_ramu_flooded_harvest", "bg_ramu_secret_forest_market",
    "bg_ramu_grain_shop", "bg_ramu_lender_courtyard",
}


class RamuStoryTests(unittest.TestCase):
    def test_all_scenes_and_reviewed_plates(self):
        story = json.loads(STORY.read_text(encoding="utf-8"))
        reg = registry()
        report = reg.preflight(story)
        self.assertTrue(report["ready_to_render"], report["errors"])
        self.assertEqual(len(story["scenes"]), 51)
        self.assertEqual(sum(len(scene["speech"]) for scene in story["scenes"]), 96)
        self.assertTrue(AI_BACKGROUNDS <= {scene["background"] for scene in story["scenes"]})
        for bg in AI_BACKGROUNDS:
            entry = reg.entry(bg)
            self.assertEqual(entry["status"], "approved")
            self.assertEqual(hashlib.sha256(reg.safe_path(entry["file"]).read_bytes()).hexdigest(),
                             entry["art_sha256"])
        for prop in ("prop_grain_sack", "prop_land_documents"):
            self.assertIsNotNone(prop_grip.approved(prop))
        self.assertEqual(location("पानी में डूबे खेत"), "bg_ramu_flooded_harvest")
        self.assertEqual(location("रहस्यमयी चोर बाजार"), "bg_ramu_secret_forest_market")
        self.assertEqual(location("रामू की नई दुकान"), "bg_ramu_grain_shop")
        self.assertEqual(location("साहूकार का आँगन"), "bg_ramu_lender_courtyard")

    def test_measured_pacing_without_blank_narrative_holds(self):
        story = json.loads(STORY.read_text(encoding="utf-8"))
        cfg = story["settings"]["pacing"]
        self.assertEqual(cfg["timing"], "auto")
        self.assertAlmostEqual(cfg["sceneLead"] + cfg["sceneTail"], .5)
        cast = {}
        for scene in story["scenes"]:
            actors = {a["id"]: a for a in scene["actors"]}
            for actor in actors.values():
                self.assertEqual(cast.setdefault(actor["id"], actor["asset"]), actor["asset"])
            lines = scene["speech"]
            for speech in lines:
                self.assertIn(speech["speaker"], {"narrator", *actors})
            if "minimum_duration" in scene:
                self.assertTrue(any(a.get("action") == "walk" for a in actors.values()))
            clips = [(np.full(round(max(1.1, len(line["text"])*.052)*RATE), .08,
                              dtype=np.float32), {}) for line in lines]
            plan = [{"character": line["speaker"]} for line in lines]
            runtime, chunks, measured = pace_scene(scene, clips, plan, cfg, 30)
            self.assertEqual(len(chunks), len(lines))
            for earlier, later in zip(measured, measured[1:]):
                self.assertGreaterEqual(later["start"], earlier["end"])
                self.assertAlmostEqual(later["gap_from_previous"], .24, places=3)
            self.assertGreaterEqual(runtime["duration"], measured[-1]["end"])
            if "minimum_duration" not in scene:
                self.assertLess(runtime["duration"] - measured[-1]["end"], .32)


if __name__ == "__main__":
    unittest.main()
