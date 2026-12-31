import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools.asset_generation.structured_cases import compile_cases, FIELDS


class StructuredAssetCasesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src, self.out = self.root / "source.json", self.root / "output.json"
        self.case = {"id": "draft_test", "kind": "character", "width": 512, "height": 512,
                     "seed": 9, "visual": {key: f"test {key}" for key in FIELDS}}

    def write(self, cases):
        self.src.write_text(json.dumps(cases))

    def test_compiles_all_fields_in_order(self):
        self.write([self.case])
        result = compile_cases(self.src, self.out)
        self.assertEqual(result[0]["prompt"], ". ".join(f"test {key}" for key in FIELDS))
        self.assertEqual(result[0]["seed"], 9)

    def test_rejects_missing_and_invalid_visual_fields(self):
        for value in ("", [], 42, "x" * 261):
            bad = copy.deepcopy(self.case)
            bad["visual"]["style"] = value
            self.write([bad])
            with self.assertRaises(ValueError):
                compile_cases(self.src, self.out)
            self.assertFalse(self.out.exists())
        del self.case["visual"]["style"]
        self.write([self.case])
        with self.assertRaises(ValueError):
            compile_cases(self.src, self.out)

    def test_rejects_duplicate_ids_and_invalid_size(self):
        self.write([self.case, self.case])
        with self.assertRaises(ValueError):
            compile_cases(self.src, self.out)
        self.assertFalse(self.out.exists())
        self.case["width"] = 513
        self.write([self.case])
        with self.assertRaises(ValueError):
            compile_cases(self.src, self.out)
        self.assertFalse(self.out.exists())

    def test_preserves_existing_output(self):
        self.write([self.case])
        self.out.write_text("existing")
        with self.assertRaises(FileExistsError):
            compile_cases(self.src, self.out)
        self.assertEqual(self.out.read_text(), "existing")


if __name__ == "__main__":
    unittest.main()
