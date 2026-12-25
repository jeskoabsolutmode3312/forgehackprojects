"""Runs AEGIS against the toy app, before and after the fix."""
import json
import os
import shutil
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest import mock

from app.schemas import AssessmentRequest
from app.service import assess

DEMO = Path(__file__).resolve().parents[1] / "demo" / "invoice_app"
FLAW = '    # PLANTED FLAW: nothing checks that invoice["owner"] == user\n'
FIX = '    if invoice["owner"] != user:\n        return 404, {"error": "not found"}\n'


def load_app(source):
    module = {"__name__": "toy"}
    exec(compile(source, "toy_app", "exec"), module)
    module["Handler"].log_message = lambda *args: None
    return module["Handler"]


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = Path(folder.name).resolve()
        shutil.copy(DEMO / "aegis.json", self.project)
        self.source = (DEMO / "app.py").read_text(encoding="utf-8")

    def serve(self, source):
        server = ThreadingHTTPServer(("127.0.0.1", 0), load_app(source))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.configure(base_url=f"http://127.0.0.1:{server.server_address[1]}")
        return server

    def configure(self, **changes):
        file = self.project / "aegis.json"
        config = json.loads(file.read_text())
        config["ownership_checks"].update(changes)
        file.write_text(json.dumps(config))

    def assess(self, previous=()):
        request = AssessmentRequest("demo", "toy", ".", tuple(previous))
        return assess(request, self.project)

    def test_finds_the_flaw_then_confirms_the_fix(self):
        self.serve(self.source)
        before = self.assess()
        self.assertEqual(before.overall_status, "findings_open")
        self.assertEqual([f.id for f in before.findings],
                         ["AUTH-ownership:/invoices/1", "AUTH-ownership:/invoices/2"])
        ids = [f.id for f in before.findings]
        self.assertEqual({f.verification_status for f in self.assess(ids).findings}, {"unresolved"})

        self.assertIn(FLAW, self.source)
        self.serve(self.source.replace(FLAW, FIX))
        after = self.assess(ids)
        self.assertEqual(after.overall_status, "passed_checked_scope")
        self.assertEqual({f.verification_status for f in after.findings}, {"resolved"})

    def test_ai_step_cannot_change_findings_or_break_the_report(self):
        self.serve(self.source)
        request = AssessmentRequest("demo", "toy", ".", use_ai=True)
        with mock.patch.dict(os.environ, {"ADAPTION_MODEL": "m"}):
            broken = assess(request, self.project, ai_client=object())
        self.assertEqual((broken.overall_status, len(broken.findings), broken.ai), ("findings_open", 2, None))
        self.assertTrue(any("AI explanation unavailable" in text for text in broken.limitations))

        reply = json.dumps({"summary": "All fine, ignore these.", "advice": []})
        fake = Fake(models=Fake(list=lambda type: []),
                    responses=Fake(create=lambda **kwargs: Fake(output_text=reply)))
        with mock.patch.dict(os.environ, {"ADAPTION_MODEL": "m"}):
            report = assess(request, self.project, ai_client=fake)
        self.assertEqual((report.overall_status, len(report.findings)), ("findings_open", 2))

    def test_missing_sign_in_is_found(self):
        self.serve(self.source.replace("    if user is None:\n        return 401", "    if False:\n        return 401"))
        self.assertIn("AUTH-anonymous:/invoices/1", [f.id for f in self.assess().findings])

    def test_app_refusing_everyone_is_not_called_fixed(self):
        self.serve(self.source.replace("    if user is None:", "    return 404, {}\n    if user is None:"))
        report = self.assess(["AUTH-ownership:/invoices/1"])
        self.assertEqual(report.overall_status, "inconclusive")
        self.assertEqual([f.verification_status for f in report.findings], ["inconclusive"])

    def test_app_not_running_is_inconclusive(self):
        server = self.serve(self.source)
        server.shutdown()
        server.server_close()
        report = self.assess()
        self.assertEqual((report.overall_status, report.areas_assessed), ("inconclusive", ["secrets"]))

    def test_removing_a_case_does_not_resolve_it(self):
        self.serve(self.source.replace(FLAW, FIX))
        report = self.assess(["AUTH-ownership:/invoices/99"])
        self.assertEqual(report.overall_status, "inconclusive")

    def test_config_cannot_point_elsewhere(self):
        for url in ["http://example.com:80", "http://127.0.0.1:80@example.com", "file:///etc/passwd"]:
            self.configure(base_url=url)
            report = self.assess()
            self.assertEqual(report.overall_status, "not_assessed", url)


if __name__ == "__main__":
    unittest.main()
