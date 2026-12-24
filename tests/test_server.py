import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from app.config import Settings
from app.server import make_server

GOOD = {"project_name": "demo", "project_description": "toy", "repository_path": "project"}


class ServerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        (Path(folder.name) / "project").mkdir()
        self.server = make_server(Settings("127.0.0.1", 0, Path(folder.name)))  # 0 = any free port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        self.addCleanup(connection.close)
        if isinstance(body, dict):
            body = json.dumps(body)
        connection.request(method, path, body, {"Content-Type": "application/json", **(headers or {})})
        response = connection.getresponse()
        return response.status, json.loads(response.read())

    def test_health(self):
        expected = {"status": "ok", "service": "aegis", "version": "0.1.0"}
        self.assertEqual(self.call("GET", "/health"), (200, expected))

    def test_assessment_never_claims_safety(self):
        status, report = self.call("POST", "/assess", GOOD)
        self.assertEqual((status, report["overall_status"]), (200, "not_assessed"))
        self.assertEqual(report["areas_assessed"], [])

    def test_malformed_json(self):
        for body in ["not json", "", b"\xff\xfe", "[" * 50000]:
            self.assertEqual(self.call("POST", "/assess", body)[0], 400, body[:20])

    def test_missing_or_wrong_fields(self):
        status, reply = self.call("POST", "/assess", {})
        self.assertEqual((status, len(reply["details"])), (422, 3))
        for body in ["[]", json.dumps({**GOOD, "project_name": 5}), json.dumps({**GOOD, "extra": 1})]:
            self.assertEqual(self.call("POST", "/assess", body)[0], 422, body)

    def test_body_too_large(self):
        # Only declare the size: the server must refuse before reading it.
        self.assertEqual(self.call("POST", "/assess", "", {"Content-Length": "1000000"})[0], 413)

    def test_path_outside_root_or_missing(self):
        for path in ["..", "/etc", "missing", "bad\x00path"]:
            body = {**GOOD, "repository_path": path}
            self.assertEqual(self.call("POST", "/assess", body)[0], 400, path)

    def test_other_requests_get_json_errors(self):
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertEqual(self.call("PUT", "/assess")[0], 501)
        self.assertEqual(self.call("GET", "/health", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.call("POST", "/assess", "{}", {"Content-Type": "text/plain"})[0], 415)


if __name__ == "__main__":
    unittest.main()
