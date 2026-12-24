"""Adaption is faked here: no key, network or credits."""
import json
import os
import unittest
from types import SimpleNamespace as Fake
from unittest import mock

from app import brain
from app.schemas import Finding

FINDING = Finding("AUTH-1", "authentication", "title", "high", "high", "app.py", None,
                  "description", "bob got alice's invoice", "impact", "fix", "not_verified")
GOOD = {"summary": "Fix ownership first.",
        "advice": [{"finding_id": "AUTH-1", "explanation": "why", "suggested_fix": "how"}]}


def client(reply="", error=None, models=("test-model",), sent=None):
    def create(**kwargs):
        if sent is not None:
            sent.update(kwargs)
        if error:
            raise error
        return Fake(output_text=reply)

    listing = Fake(data=[Fake(id=name) for name in models])
    return Fake(models=Fake(list=lambda type: listing), responses=Fake(create=create))


@mock.patch.dict(os.environ, {"ADAPTION_MODEL": "test-model"})
class BrainTests(unittest.TestCase):
    def test_good_answer_even_inside_a_code_fence(self):
        sent = {}
        reply = "```json\n" + json.dumps(GOOD) + "\n```"
        answer = brain.explain("toy app", [FINDING], client(reply, sent=sent))
        self.assertEqual((answer["model"], answer["summary"]), ("test-model", GOOD["summary"]))
        self.assertEqual(sent["model"], "test-model")
        self.assertIn("bob got alice", sent["input"])

    def test_bad_answers_are_ignored(self):
        invented = {**GOOD, "advice": [{**GOOD["advice"][0], "finding_id": "MADE-UP"}]}
        for reply in ["no json", "{}", "[1]", json.dumps(invented), None]:
            with self.assertRaises(brain.BrainError, msg=reply):
                brain.explain("toy app", [FINDING], client(reply))

    def test_errors_do_not_leak_details(self):
        with self.assertRaises(brain.BrainError) as caught:
            brain.explain("toy", [FINDING], client(error=ConnectionError("sk-secret")))
        self.assertNotIn("sk-secret", str(caught.exception))

    def test_unknown_model_is_refused(self):
        with self.assertRaises(brain.BrainError):
            brain.explain("toy", [FINDING], client(json.dumps(GOOD), models=("other",)))

    def test_missing_key(self):
        with mock.patch.dict(os.environ, {"ADAPTION_API_KEY": ""}):
            with self.assertRaises(brain.BrainError):
                brain.make_client()


if __name__ == "__main__":
    unittest.main()
