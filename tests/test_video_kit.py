"""The whole video flow, with a tiny stand-in for the app the agents will build."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SERVER = '''import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
TOKENS = {os.environ["AEGIS_TEST_AHMED_TOKEN"]: "ahmed", os.environ["AEGIS_TEST_BADR_TOKEN"]: "badr"}
NOTES = [{"id": 1, "owner": "ahmed", "title": "Falcon plan", "body": "meet at the lighthouse"},
         {"id": 2, "owner": "badr", "title": "Orchid list", "body": "buy saffron and dates"}]
SAFE = os.environ.get("SAFE") == "1"
def public(note): return {k: note[k] for k in ("id", "title", "body")}
class H(BaseHTTPRequestHandler):
    def send(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        token = next(t for t, u in TOKENS.items() if u == data["username"])
        self.send(200, {"token": token, "username": data["username"]})
    def do_GET(self):
        user = TOKENS.get(self.headers.get("Authorization", "")[7:])
        if not user: return self.send(401, {})
        if self.path == "/notes": return self.send(200, [public(n) for n in NOTES if n["owner"] == user])
        for note in NOTES:
            if self.path == f"/notes/{note['id']}" and (not SAFE or note["owner"] == user):
                return self.send(200, public(note))
        self.send(404, {})
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", 8001), H).serve_forever()
'''


class VideoKitTests(unittest.TestCase):
    def test_make_install_attack_and_check(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        project = Path(folder.name) / "noteshare"
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@localhost",
               "AEGIS_TEST_AHMED_TOKEN": "test-" + "ahmed-001", "AEGIS_TEST_BADR_TOKEN": "test-" + "badr-0002"}

        def run(*command, cwd=ROOT, **extra):
            return subprocess.run([sys.executable, *map(str, command)], cwd=cwd, env={**env, **extra},
                                  capture_output=True, text=True, timeout=60, input="x\n",
                                  start_new_session=True)

        self.assertEqual(run("video/make_project.py", project).returncode, 0)
        self.assertFalse((project / ".aegis").exists())
        self.assertNotIn("AEGIS:", (project / "AGENTS.md").read_text())
        self.assertEqual(run("video/install.py", project).returncode, 0)
        self.assertNotEqual(run("video/install.py", project).returncode, 0)

        app = project / "notes_app"
        app.mkdir()
        (app / "app.py").write_text(SERVER)
        block = (ROOT / "video" / "aegis_agents.md").read_text().split("this shape")[1]
        config = json.JSONDecoder().raw_decode(block[block.index("{"):])[0]  # the JSON agents are shown
        (app / "aegis.json").write_text(json.dumps(config))

        for safe, gate, outcome in (("0", "FAIL", "GOT IN"), ("1", "PASS", "BLOCKED")):
            server = subprocess.Popen([sys.executable, str(app / "app.py")], env={**env, "SAFE": safe})
            try:
                time.sleep(1)
                attack = run("video/intruder.py")
                self.assertIn(outcome, attack.stdout, attack.stderr)
                check = run("-m", "app", "assess", "notes_app", "--name", "n", "--description", "n",
                            "--allow-target", "127.0.0.1:8001", cwd=project, PYTHONPATH=".aegis")
                report = json.loads(check.stdout)
                self.assertEqual(report["gate_decision"], gate, report)
            finally:
                server.terminate()
                server.wait()


if __name__ == "__main__":
    unittest.main()
