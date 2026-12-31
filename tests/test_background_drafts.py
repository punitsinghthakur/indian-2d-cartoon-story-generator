import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from PIL import Image, ImageDraw
from tools.asset_generation import background_drafts as d


def fixture_generator(request, directory):
    """Diagnostic plate, deliberately not AI-generated."""
    directory = Path(directory)
    image = Image.new("RGB", (d.WIDTH, d.HEIGHT), "#9bd6eb")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 285, d.WIDTH, d.HEIGHT), fill="#d7b986")
    draw.rectangle((200, 100, 570, 285), fill="#fff1cb")
    draw.rectangle((350, 170, 425, 285), fill="#426e70")
    draw.rectangle((85, 207, 120, 285), fill="#a72c29")
    image.save(directory / "raw.png")
    (directory / "benchmark.json").write_text(json.dumps({
        "status": "completed", "model": d.cpu.MODEL, "revision": d.cpu.REVISION,
        "registered": False, "steps": d.cpu.STEPS,
        "images": [{"fixture": True, **{k: request[k] for k in ("id", "prompt", "seed")},
                    "kind": "background", "width": d.WIDTH, "height": d.HEIGHT}],
    }))


class BackgroundDraftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.request = {"id": "bg_test_unique_workshop", "description": "Test background",
                        "prompt": "A diagnostic cartoon workshop with empty ground", "seed": 1234}
        self.key = d.fingerprint(self.request)
        self.request_path = self.root / (self.request["id"] + ".json")
        self.request_path.write_text(json.dumps(self.request))

    def test_plan_missing_and_approved(self):
        reg = Mock()
        reg.resolve.return_value = None
        jobs, skipped = d.plan(self.root, reg)
        self.assertEqual(jobs, [{"id": self.request["id"], "key": self.key}])
        self.assertFalse(skipped)
        reg.resolve.return_value = {"id": self.request["id"], "type": "background"}
        reg.inspect.return_value = {"status": "ready"}
        jobs, skipped = d.plan(self.root, reg)
        self.assertFalse(jobs)
        self.assertEqual(skipped, [self.request["id"]])

    def test_fingerprint_changes_with_prompt_seed(self):
        for change in ({"seed": 7}, {"prompt": "Another landscape"}):
            self.assertNotEqual(self.key, d.fingerprint({**self.request, **change}))

    def test_invalid_request(self):
        path = self.root / (self.request["id"] + ".json")
        for change in ({"id": "../assets"}, {"seed": True}, {"prompt": ""},
                       {"description": "a" * 201}, {"extra": 1}):
            path.write_text(json.dumps({**self.request, **change}))
            with self.assertRaises(ValueError):
                d.read_request(path)

    def test_miss_then_hit_without_generation(self):
        gen = Mock(side_effect=fixture_generator)
        folder, hit = d.ensure_draft(self.request, self.key, self.root, generate=gen)
        self.assertFalse(hit)
        self.assertTrue(folder.is_dir())
        again, hit = d.ensure_draft(self.request, self.key, self.root,
                                    generate=gen, cache_only=True)
        self.assertEqual(folder, again)
        self.assertTrue(hit)
        gen.assert_called_once()

    def test_cache_only_miss(self):
        gen = Mock()
        with self.assertRaises(FileNotFoundError):
            d.ensure_draft(self.request, self.key, self.root, generate=gen, cache_only=True)
        gen.assert_not_called()

    def test_reject_corrupt_cache(self):
        folder, _ = d.ensure_draft(self.request, self.key, self.root, fixture_generator)
        (folder / "raw.png").write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            d.ensure_draft(self.request, self.key, self.root, fixture_generator)

    def test_reject_modified_report(self):
        folder, _ = d.ensure_draft(self.request, self.key, self.root, fixture_generator)
        (folder / "benchmark.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "benchmark hash mismatch"):
            d.ensure_draft(self.request, self.key, self.root, fixture_generator)

    def test_failed_generation_not_cached(self):
        gen = Mock(side_effect=RuntimeError("inference unavailable"))
        with self.assertRaises(RuntimeError):
            d.ensure_draft(self.request, self.key, self.root, gen)
        self.assertFalse((self.root / self.key).exists())

    def test_export_widescreen_draft_no_approval(self):
        folder, hit = d.ensure_draft(self.request, self.key, self.root, fixture_generator)
        output = d.export_draft(folder, self.request, self.key, hit, self.root / "outputs")
        with Image.open(output / "background.png") as image:
            self.assertEqual(image.size, (768, 432))
        review = json.loads((output / "review.json").read_text())
        self.assertFalse(review["production_approved"])
        self.assertFalse(review["registered"])
        self.assertEqual(review["geometry_status"], "unreviewed")

    def test_approved_existing_background_skip_and_conflict_block(self):
        reg = Mock()
        reg.resolve.return_value = {"id": self.request["id"], "type": "background"}
        reg.inspect.return_value = {"status": "ready"}
        self.assertEqual(d.registry_state(self.request, reg), "approved")
        reg.inspect.return_value = {"status": "planned"}
        with self.assertRaisesRegex(ValueError, "manual review"):
            d.registry_state(self.request, reg)
        reg.resolve.return_value = {"id": "different", "type": "background"}
        with self.assertRaises(ValueError):
            d.registry_state(self.request, reg)
