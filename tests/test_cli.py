import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from app.__main__ import main


class CliTests(unittest.TestCase):
    def run_cli(self, *arguments):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"AEGIS_PROJECT_ROOT": folder}):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = main(list(arguments))
        return code, out.getvalue()

    def test_health(self):
        self.assertEqual(self.run_cli("health"), (0, "aegis 0.1.0: ok\n"))

    def test_assess(self):
        code, out = self.run_cli("assess", ".", "--name", "demo", "--description", "toy")
        self.assertEqual((code, json.loads(out)["overall_status"]), (0, "not_assessed"))

    def test_assess_outside_root(self):
        self.assertEqual(self.run_cli("assess", "..", "--name", "demo", "--description", "toy")[0], 2)


if __name__ == "__main__":
    unittest.main()
