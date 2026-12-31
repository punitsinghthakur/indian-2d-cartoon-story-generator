import json
import unittest
from pathlib import Path

from cartoon.catalog.asset_registry import AssetRegistry
from tools.asset_generation import background_drafts as drafts
from cartoon.skeleton import prop_grip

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
