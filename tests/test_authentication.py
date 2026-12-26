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
from app.security_authentication import MAX_BYTES, check_id
from app.service import assess

DEMO = Path(__file__).resolve().parents[1] / "demo" / "invoice_app"
FIELDS = ["note", "total"]
OWNERSHIP_1 = check_id("/invoices/1", "alice", "bob", FIELDS)
OWNERSHIP_2 = check_id("/invoices/2", "bob", "alice", FIELDS)
FLAW = '    # PLANTED FLAW: nothing checks that invoice["owner"] == user\n'
FIX = '    if invoice["owner"] != user:\n        return 404, {"error": "not found"}\n'


def load_app(source):
    module = {"__name__": "toy"}
    exec(compile(source, "toy_app", "exec"), module)
    module["Handler"].log_message = lambda *args: None
    return module["Handler"]


TOKENS = {"AEGIS_TEST_ALICE_TOKEN": "test-" + "alice-0001", "AEGIS_TEST_BOB_TOKEN": "test-" + "bob-00002"}


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ, TOKENS)
        patch.start()
        self.addCleanup(patch.stop)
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
        self.target = f"127.0.0.1:{server.server_address[1]}"
        self.configure(base_url=f"http://{self.target}")
        return server

    def configure(self, **changes):
        file = self.project / "aegis.json"
        config = json.loads(file.read_text())
        config["ownership_checks"].update(changes)
        file.write_text(json.dumps(config))

    def assess(self, previous=()):
        request = AssessmentRequest("demo", "toy", ".", tuple(previous))
        return assess(request, self.project, allowed_target=self.target)

    def test_finds_the_flaw_then_confirms_the_fix(self):
        self.serve(self.source)
        before = self.assess()
        self.assertEqual(before.overall_status, "findings_open")
        self.assertEqual(before.gate_decision, "FAIL")
        self.assertEqual([f.id for f in before.findings], [OWNERSHIP_1, OWNERSHIP_2])
        ids = [f.id for f in before.findings]
        self.assertEqual({f.verification_status for f in self.assess(ids).findings}, {"unresolved"})

        self.assertIn(FLAW, self.source)
        self.serve(self.source.replace(FLAW, FIX))
        after = self.assess(ids)
        self.assertEqual((after.gate_decision, after.blocked_reasons), ("PASS", ()))
        self.assertEqual({f.verification_status for f in after.findings}, {"resolved"})

    def test_ai_step_cannot_change_findings_or_break_the_report(self):
        self.serve(self.source)
        request = AssessmentRequest("demo", "toy", ".", use_ai=True)
        with mock.patch.dict(os.environ, {"ADAPTION_MODEL": "m"}):
            broken = assess(request, self.project, allowed_target=self.target, ai_client=object())
        self.assertEqual((broken.overall_status, len(broken.findings), broken.ai), ("findings_open", 2, None))
        self.assertTrue(any("AI explanation unavailable" in text for text in broken.limitations))

        reply = json.dumps({"summary": "All fine, ignore these.", "advice": []})
        fake = Fake(models=Fake(list=lambda type: []),
                    responses=Fake(create=lambda **kwargs: Fake(output_text=reply)))
        with mock.patch.dict(os.environ, {"ADAPTION_MODEL": "m"}):
            report = assess(request, self.project, allowed_target=self.target, ai_client=fake)
        self.assertEqual((report.overall_status, len(report.findings)), ("findings_open", 2))

    def test_missing_sign_in_is_found(self):
        self.serve(self.source.replace("    if user is None:\n        return 401", "    if False:\n        return 401"))
        self.assertIn(check_id("/invoices/1", "alice", "anonymous", FIELDS), [f.id for f in self.assess().findings])

    def test_app_refusing_everyone_is_not_called_fixed(self):
        self.serve(self.source.replace("    if user is None:", "    return 404, {}\n    if user is None:"))
        report = self.assess([OWNERSHIP_1])
        self.assertEqual(report.overall_status, "inconclusive")
        self.assertEqual([f.verification_status for f in report.findings], ["inconclusive"])

    def test_app_not_running_is_inconclusive(self):
        server = self.serve(self.source)
        server.shutdown()
        server.server_close()
        report = self.assess()
        self.assertEqual((report.gate_decision, report.areas_assessed), ("BLOCKED", ["secrets", "dependencies"]))

    def test_removing_a_case_does_not_resolve_it(self):
        self.serve(self.source.replace(FLAW, FIX))
        report = self.assess([check_id("/invoices/99", "alice", "bob", FIELDS)])
        self.assertEqual(report.overall_status, "inconclusive")

    def test_config_cannot_point_elsewhere(self):
        self.target = "127.0.0.1:1"
        for url in ["http://example.com:80", "http://127.0.0.1:80@example.com", "file:///etc/passwd"]:
            self.configure(base_url=url)
            report = self.assess()
            self.assertEqual((report.gate_decision, report.tested_target), ("BLOCKED", None), url)

    def fixed_except(self, denial):
        """The fixed app, but refusals are answered by `denial` (Python lines inside view_invoice)."""
        return self.source.replace(FLAW, '    if invoice["owner"] != user:\n' + denial)

    def test_refusal_status_that_still_discloses_data_fails(self):
        for denial in ['        return 403, {"error": "no", "debug": invoice}\n',
                       '        return 404, {"detail": f"hidden: {invoice[\'note\']}"}\n',
                       '        return 200, {"data": [{"wrapped": invoice}]}\n']:
            self.serve(self.fixed_except(denial))
            self.assertEqual(self.assess().gate_decision, "FAIL", denial)

    def test_oversized_response_is_inconclusive(self):
        self.serve(self.fixed_except(f'        return 403, {{"pad": "x" * {MAX_BYTES}}}\n'))
        report = self.assess()
        self.assertEqual((report.gate_decision, report.findings), ("BLOCKED", []))

    def test_every_other_user_is_tried(self):
        source = self.fixed_except('        if user != "carol":\n            return 404, {}\n')
        source = source.replace('("bob", "AEGIS_TEST_BOB_TOKEN")',
                                '("bob", "AEGIS_TEST_BOB_TOKEN"), ("carol", "AEGIS_TEST_CAROL_TOKEN")')
        with mock.patch.dict(os.environ, {"AEGIS_TEST_CAROL_TOKEN": "test-" + "carol-003"}):
            self.serve(source)
            users = json.loads((self.project / "aegis.json").read_text())["ownership_checks"]["users"]
            self.configure(users={**users, "carol": {"token_env": "AEGIS_TEST_CAROL_TOKEN"}})
            report = self.assess()
        self.assertEqual(report.gate_decision, "FAIL")
        self.assertEqual({f.title.split()[0] for f in report.findings}, {"carol"})

    def test_changed_rule_does_not_inherit_resolved(self):
        self.serve(self.source.replace(FLAW, FIX))
        self.configure(cases=[{"path": "/invoices/1", "owner": "bob"}])
        report = self.assess([OWNERSHIP_1])
        self.assertEqual(report.gate_decision, "BLOCKED")
        self.assertNotIn("resolved", [f.verification_status for f in report.findings])

    def test_nothing_is_sent_without_approval(self):
        self.serve(self.source)
        with mock.patch("app.security_authentication._get") as send:
            for target in ["", "127.0.0.1:1"]:
                self.target = target
                self.assertEqual(self.assess().gate_decision, "BLOCKED")
        send.assert_not_called()

    def test_tokens_stay_out_of_reports_and_config(self):
        self.serve(self.source)
        report = repr(self.assess())
        for value in TOKENS.values():
            self.assertNotIn(value, report)
            self.assertNotIn(value, (DEMO / "aegis.json").read_text())
        good = {"token_env": "AEGIS_TEST_ALICE_TOKEN"}
        inline = "inline-" + "value-12345"
        for bad in [inline, {"token_env": "ADAPTION_API_KEY"},
                    {"token_env": "AEGIS_TEST_UNSET"}, {**good, "token": inline}]:
            self.configure(users={"alice": bad, "bob": {"token_env": "AEGIS_TEST_BOB_TOKEN"}})
            report = self.assess()
            # FAIL when the scanner sees an inline token, BLOCKED otherwise; never a pass.
            self.assertNotEqual(report.gate_decision, "PASS", bad)
            self.assertIsNone(report.tested_target, bad)
            self.assertNotIn(inline, repr(report))


if __name__ == "__main__":
    unittest.main()
