import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROVENANCE = Path(__file__).resolve().parent / "provenance" / "source_units.json"
PACKAGES = [
    "effect_recovery", "load_scheduler", "recovery_races", "retrieval_lab",
    "knowledge_lifecycle", "planner_comparison", "trust_deployment", "supply_chain",
    "evaluation_audit", "evidence_audit", "companion_guide",
]


class Provenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.body = json.loads(PROVENANCE.read_text(encoding="utf-8"))

    def test_reader_entries(self):
        chapters = self.body["reader_chapters"]
        self.assertEqual(len(chapters), 30)
        self.assertEqual([item["reader"] for item in chapters], list(range(1, 31)))

    def test_source_entries(self):
        units = self.body["source_units"]
        self.assertEqual(len(units), 48)
        self.assertEqual([item["unit"] for item in units], [f"{n:02d}" for n in range(1, 49)])

    def test_script_bytes(self):
        for item in self.body["source_units"]:
            path = ROOT / item["path"]
            data = path.read_bytes()
            self.assertEqual(len(data), item["bytes"], item["path"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), item["sha256"], item["path"])

    def test_formal_claims_are_labeled_as_claims(self):
        formal = self.body["formal_claims"]
        self.assertIn("not reproduced", formal["status"])
        self.assertEqual(set(formal["configs"]), {"A", "B", "C", "D", "E", "F", "Vacuity"})
        self.assertIn("217", formal["configs"]["C"])
        self.assertIn("1,182", formal["configs"]["F"])

    def test_named_packages_and_formal_artifacts_exist(self):
        companion = ROOT / "companion"
        for name in PACKAGES:
            self.assertTrue((companion / name).is_dir(), name)
        self.assertTrue((companion / "companion_guide" / "formal" / "RefundWorkflow.tla").is_file())
        self.assertTrue((companion / "companion_guide" / "check_stateful.py").is_file())


if __name__ == "__main__":
    unittest.main()
