import tempfile
import unittest
from pathlib import Path

from app.schemas import AssessmentRequest
from app.service import assess


class DependencyTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def run_assess(self, previous=(), osv=True, query=lambda *package: []):
        request = AssessmentRequest("demo", "toy", ".", tuple(previous), use_osv=osv)
        return assess(request, self.root, osv_query=query)

    def complete(self, **options):
        return "dependencies" in self.run_assess(**options).areas_assessed

    def test_vulnerability_fails_then_resolves(self):
        (self.root / "requirements.txt").write_text("Some_Package==1.0\n")
        bad = self.run_assess(query=lambda eco, name, version: ["GHSA-test"] if version == "1.0" else [])
        self.assertEqual(bad.gate_decision, "FAIL")
        ids = [f.id for f in bad.findings]
        (self.root / "requirements.txt").write_text("Some_Package==1.1\n")
        self.assertEqual([f.verification_status for f in self.run_assess(ids).findings], ["resolved"])
        unsure = self.run_assess(ids, osv=False)
        self.assertEqual((unsure.gate_decision, unsure.findings), ("BLOCKED", []))

    def test_anything_unchecked_is_incomplete(self):
        def broken(*package):
            raise OSError("offline")

        (self.root / "requirements.txt").write_text("thing==1.0\n")
        self.assertFalse(self.complete(osv=False))
        self.assertFalse(self.complete(query=broken))
        self.assertTrue(self.complete())
        (self.root / "requirements.txt").write_text("thing>=1.0\n")
        self.assertFalse(self.complete())

    def test_undeclared_import_and_missing_lock(self):
        (self.root / "app.py").write_text("import os\nimport flask\n")
        self.assertFalse(self.complete())
        (self.root / "app.py").write_text("import os\n")
        self.assertTrue(self.complete())
        (self.root / "package.json").write_text('{"dependencies": {"express": "^4"}}')
        self.assertFalse(self.complete())
        (self.root / "package-lock.json").write_text('{"packages": {"node_modules/express": {"version": "4.0.0"}}}')
        self.assertTrue(self.complete())


if __name__ == "__main__":
    unittest.main()
