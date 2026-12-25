import tempfile
import unittest
from pathlib import Path

from app.schemas import AssessmentRequest
from app.service import assess

FAKE = "planted-" + "value-123456"


class SecretTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root / "config.py"

    def run_assess(self, previous=()):
        request = AssessmentRequest("demo", "toy", ".", tuple(previous))
        return assess(request, self.root)

    def test_find_hide_and_resolve(self):
        self.file.write_text(f'PASSWORD = "{FAKE}"\n')
        first = self.run_assess()
        self.assertEqual(first.overall_status, "findings_open")
        self.assertNotIn(FAKE, repr(first))
        ids = [f.id for f in first.findings]
        self.file.write_text(f'\n\nPASSWORD = "{FAKE}"\n')  # moved, not fixed
        self.assertEqual(self.run_assess(ids).findings[0].verification_status, "unresolved")
        self.file.write_text('PASSWORD = os.environ["PASSWORD"]\n')
        fixed = self.run_assess(ids)
        self.assertEqual(fixed.findings[0].verification_status, "resolved")
        self.assertEqual(fixed.overall_status, "passed_checked_scope")

    def test_deleted_file_is_not_called_resolved(self):
        self.file.write_text(f'PASSWORD = "{FAKE}"\n')
        ids = [f.id for f in self.run_assess().findings]
        self.file.unlink()
        self.assertEqual(self.run_assess(ids).overall_status, "inconclusive")

    def test_placeholder_ignored(self):
        self.file.write_text('API_KEY = "your-key-goes-here"\n')
        self.assertEqual(self.run_assess().findings, [])


if __name__ == "__main__":
    unittest.main()
