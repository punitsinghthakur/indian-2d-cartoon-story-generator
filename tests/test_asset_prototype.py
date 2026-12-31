import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tools.asset_generation import benchmark as b


class AssetPrototypeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.cases = b.read_cases(b.CASES)

    def make_image(self, pipeline, case):
        image = Image.new("RGB", (case["width"], case["height"]), "white")
        image.putpixel((20, 20), (0, 0, 0))
        return image

    def test_cases(self):
        self.assertEqual(len(self.cases), 3)
        self.assertEqual({c["kind"] for c in self.cases}, {"character", "background"})

    def test_invalid_cases(self):
        for changes in ({"id": "../assets"}, {"width": 2000}, {"seed": True},
                        {"prompt": ""}, {"kind": "prop"}, {"id": self.cases[1]["id"]}):
            with self.subTest(changes=changes):
                path = self.directory / "cases.json"
                path.write_text(json.dumps([{**self.cases[0], **changes}, self.cases[1]]))
                with self.assertRaises(ValueError):
                    b.read_cases(path)

    def test_draft_run(self):
        result = b.run(self.cases, self.directory, lambda: "cached", lambda path: path, self.make_image)
        self.assertEqual(result["status"], "completed")
        self.assertFalse(result["registered"])
        self.assertEqual(result["steps"], 4)
        self.assertEqual(len(result["images"]), 3)
        self.assertEqual(json.loads((self.directory / "benchmark.json").read_text()), result)
        for image in result["images"]:
            self.assertEqual(image["review_status"], "draft")
            with Image.open(self.directory / image["file"]) as opened:
                self.assertEqual(opened.size, (image["width"], image["height"]))

    def test_blank_image_preserves_failure_report(self):
        with self.assertRaisesRegex(ValueError, "blank"):
            b.run(self.cases, self.directory, lambda: "cached", lambda path: path,
                  lambda _, c: Image.new("RGB", (c["width"], c["height"])))
        report = json.loads((self.directory / "benchmark.json").read_text())
        self.assertEqual(report["status"], "failed")
        self.assertFalse(report["images"])

    def test_wrong_size(self):
        with self.assertRaisesRegex(ValueError, "dimensions"):
            b.run(self.cases, self.directory, lambda: "cached", lambda path: path,
                  lambda _, c: Image.new("RGB", (1, 1)))

    def test_output_isolated_and_non_overwriting(self):
        with patch.object(b, "ROOT", self.directory):
            path = b.new_output("safe")
            self.assertEqual(path, self.directory / "output/asset-prototype/safe")
            with self.assertRaises(FileExistsError):
                b.new_output("safe")
            with self.assertRaises(ValueError):
                b.new_output("../../assets")


if __name__ == "__main__":
    unittest.main()
