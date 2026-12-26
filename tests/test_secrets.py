import json
import subprocess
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
        self.assertEqual((fixed.gate_decision, fixed.areas_assessed), ("BLOCKED", ["secrets", "dependencies"]))

    def test_deleted_file_is_not_called_resolved(self):
        self.file.write_text(f'PASSWORD = "{FAKE}"\n')
        ids = [f.id for f in self.run_assess().findings]
        self.file.unlink()
        self.assertEqual(self.run_assess(ids).gate_decision, "BLOCKED")

    def test_placeholder_ignored(self):
        self.file.write_text('API_KEY = "your-key-goes-here"\n')
        self.assertEqual(self.run_assess().findings, [])

    def write(self, name, text):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def found(self):
        report = self.run_assess()
        self.assertNotIn(FAKE, repr(report))
        return {f.file_path for f in report.findings}

    def test_config_formats_and_unfamiliar_values(self):
        self.write("a.json", json.dumps({"tokens": {"alice": FAKE}}))
        self.write("b.yaml", f"db_password: {FAKE}\n")
        self.write("c.sh", f"export API_KEY={FAKE}\n")
        self.write(".github/workflows/ci.yml", f"env:\n  SECRET_KEY: {FAKE}\n")
        self.write("d.md", 'client_secret = "' + FAKE + '"\n')
        self.write("e.py", f'DB_URL = "postgres://app:{FAKE}@localhost/db"\n')
        self.assertEqual(self.found(), {"a.json", "b.yaml", "c.sh", ".github/workflows/ci.yml", "d.md", "e.py"})

    def test_misleading_placeholder_is_still_found(self):
        self.write("x.py", 'PASSWORD = "example' + FAKE + '"\n' + 'TOKEN = "fake-' + FAKE + '"\n')
        self.assertEqual(len(self.run_assess().findings), 2)

    def test_environment_references_are_not_secrets(self):
        self.write("opencode.json", json.dumps({"apiKey": "{env:ADAPTION_API_KEY}"}))
        self.assertEqual(self.found(), set())

    def test_committed_env_is_read_but_local_one_is_not(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write(".gitignore", ".env*\n")
        self.write(".env", f"API_KEY={FAKE}\n")
        self.assertEqual(self.found(), set())
        subprocess.run(["git", "-C", str(self.root), "add", "-f", ".env"], check=True)
        self.assertEqual(self.found(), {".env"})

    def test_untracked_env_is_left_alone_without_git(self):
        self.write(".env", f"API_KEY={FAKE}\n")
        self.assertEqual(self.found(), set())


if __name__ == "__main__":
    unittest.main()
