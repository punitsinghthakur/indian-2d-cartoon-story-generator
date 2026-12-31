import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image, ImageChops, ImageDraw
from tools.asset_generation import background_drafts as d
from tools.asset_generation import background_layouts as b
from test_background_drafts import fixture_generator


class BackgroundLayoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.requests = self.root / "asset_requests" / "backgrounds"
        self.layouts = self.root / "asset_requests" / "background_layouts"
        self.landmarks = self.layouts / "landmarks"
        self.requests.mkdir(parents=True)
        self.landmarks.mkdir(parents=True)
        self.request = {"id": "bg_test_source", "description": "Diagnostic source",
                        "prompt": "Diagnostic courtyard", "seed": 42}
        (self.requests / "bg_test_source.json").write_text(json.dumps(self.request))
        fingerprint = d.fingerprint(self.request)
        folder, hit = d.ensure_draft(self.request, fingerprint, self.root / "cache",
                                     fixture_generator)
        self.source = d.export_draft(folder, self.request, fingerprint, hit, self.root / "drafts")
        self.sprite = self.landmarks / "sign.png"
        sprite = Image.new("RGBA", (40, 40))
        ImageDraw.Draw(sprite).rectangle((5, 5, 34, 34), fill=(190, 20, 80, 255))
        sprite.save(self.sprite)
        self.spec = {"id": "bg_test_layout", "description": "Diagnostic new location",
                     "source": {"request_id": self.request["id"], "run_id": 123,
                                "artifact_name": "background-draft-bg_test_source-123-1",
                                "fingerprint": fingerprint,
                                "sha256": d.digest((self.source / "background.png").read_bytes())},
                     "landmarks": [{"id": "sign", "file": "sign.png",
                                    "sha256": d.digest(self.sprite.read_bytes()),
                                    "box": [100, 100, 40, 40], "purpose": "Visible diagnostic sign"}],
                     "walk": {"from_x": .16, "to_x": .78, "ground_y": .90, "height": .36}}
        self.path = self.layouts / "bg_test_layout.json"
        self.write(self.spec)
        self.base = b.verified_source(self.spec, self.source, self.requests)

    def write(self, spec):
        self.path.write_text(json.dumps(spec), encoding="utf-8")

    def test_schema_and_plan(self):
        self.assertEqual(b.read_layout(self.path), self.spec)
        reg = Mock()
        reg.resolve.return_value = None
        self.assertEqual(b.plan(self.layouts, reg), [{"id": self.spec["id"], "run_id": "123",
                         "artifact_name": self.spec["source"]["artifact_name"]}])
        reg.resolve.return_value = {"id": self.spec["id"], "type": "background"}
        reg.inspect.return_value = {"status": "ready"}
        self.assertEqual(b.plan(self.layouts, reg), [])
        reg.inspect.return_value = {"status": "planned"}
        with self.assertRaisesRegex(ValueError, "manual review"):
            b.plan(self.layouts, reg)

    def test_reject_unpinned_or_unsafe_sources(self):
        for field, value in (("run_id", True), ("sha256", "bad"),
                             ("artifact_name", "wrong"), ("request_id", "../source")):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.spec)
                changed["source"][field] = value
                self.write(changed)
                with self.assertRaises(ValueError):
                    b.read_layout(self.path)

    def test_reject_invalid_placement(self):
        for field, value in (("file", "../sign.png"), ("box", [755, 20, 40, 40]),
                             ("box", [100, 370, 40, 40]), ("box", [100, 10, 5, 5])):
            with self.subTest(field=field, value=value):
                changed = copy.deepcopy(self.spec)
                changed["landmarks"][0][field] = value
                self.write(changed)
                with self.assertRaises(ValueError):
                    b.read_layout(self.path)

    def test_reject_overlaps_and_invalid_walk(self):
        changed = copy.deepcopy(self.spec)
        changed["landmarks"].append(dict(changed["landmarks"][0], id="second"))
        self.write(changed)
        with self.assertRaisesRegex(ValueError, "overlap"):
            b.read_layout(self.path)
        changed = copy.deepcopy(self.spec)
        changed["walk"]["ground_y"] = float("nan")
        self.write(changed)
        with self.assertRaisesRegex(ValueError, "walk"):
            b.read_layout(self.path)

    def test_detect_source_tampering(self):
        (self.source / "background.png").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "Source plate hash"):
            b.verified_source(self.spec, self.source, self.requests)

    def test_detect_raw_tampering(self):
        (self.source / "raw.png").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            b.verified_source(self.spec, self.source, self.requests)

    def test_deterministic_composition_and_locality(self):
        first, evidence = b.compose_image(self.base, self.spec, self.landmarks)
        second, again = b.compose_image(self.base, self.spec, self.landmarks)
        self.assertEqual(first.tobytes(), second.tobytes())
        self.assertEqual(evidence, again)
        self.assertGreater(evidence[0]["changed_pixels"], 0)
        change = ImageChops.difference(first, self.base)
        self.assertIsNotNone(change.getbbox())
        change.paste((0, 0, 0), (100, 100, 140, 140))
        self.assertIsNone(change.getbbox())

    def test_reject_changed_or_invisible_sprite(self):
        self.sprite.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "hash"):
            b.compose_image(self.base, self.spec, self.landmarks)
        Image.new("RGBA", (40, 40)).save(self.sprite)
        self.spec["landmarks"][0]["sha256"] = d.digest(self.sprite.read_bytes())
        with self.assertRaisesRegex(ValueError, "opaque"):
            b.compose_image(self.base, self.spec, self.landmarks)

    def test_reject_stretched_sprite(self):
        self.spec["landmarks"][0]["box"] = [100, 100, 40, 65]
        with self.assertRaisesRegex(ValueError, "aspect"):
            b.compose_image(self.base, self.spec, self.landmarks)

    def test_assemble_stays_draft_and_never_replaces_output(self):
        registry = self.root / "assetRegistry.json"
        original = b'{"schema_version":1,"assets":[]}'
        registry.write_bytes(original)
        (self.root / "assets").mkdir()
        with patch.object(d, "render_sandbox_preview") as render:
            out = b.assemble(self.spec, self.source, self.root / "out", self.root)
            render.assert_called_once()
            review = json.loads((out / "review.json").read_text())
            manifest = json.loads((out / "manifest-candidate.json").read_text())
            self.assertFalse(review["production_approved"])
            self.assertFalse(review["registered"])
            self.assertEqual(review["geometry_status"], "human_review_required")
            self.assertEqual(manifest["status"], "planned")
            self.assertEqual(registry.read_bytes(), original)
            self.assertFalse(list((self.root / "assets").iterdir()))
            with self.assertRaises(FileExistsError):
                b.assemble(self.spec, self.source, self.root / "out", self.root)


if __name__ == "__main__":
    unittest.main()
