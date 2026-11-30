import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services.exam.question_review import blind_check
from services.exam.listening_policy import script_leaked_in_public


class FakeContext:
    adapter = object()
    local_id = "q01"
    spec = {"additional_prompt": ""}

    def __init__(self, slot):
        self.slot = slot
        self.solver_payload = None

    def run(self, role, payload, schema):
        if role == "solver":
            self.solver_payload = payload
            return {"derived_answer": "x", "selected_option_ids": [], "steps": []}
        raise AssertionError("unexpected agent call")


class ListeningSolverProjectionTests(unittest.TestCase):
    def _candidate(self, script):
        public = {"local_id": "q01", "kind": "short_answer", "prompt": [{"type": "text", "text": "题目"}],
            "options": [], "score_x100": 100, "material_ids": [], "children": [], "answer_space_lines": 0}
        return {"public": public, "private": {"answers": [{"local_question_id": "q01",
            "solution": "PRIVATE_ANSWER_SENTINEL", "accepted_answers": []}],
            "listening_script": script}}

    def _run(self, slot, script):
        candidate = self._candidate(script)
        original = copy.deepcopy(candidate["public"])
        ctx = FakeContext(slot)
        with patch("services.hermes_adapter.blind_runtime.BlindSolverRuntime.prepare_blind_input",
                   side_effect=lambda question: question), \
                patch("services.exam.question_review.compare_answers",
                      return_value=SimpleNamespace(to_dict=lambda: {"status": "REVIEW"})):
            blind_check(ctx, candidate)
        self.assertEqual(candidate["public"], original)
        payload = ctx.solver_payload["public_question"]
        encoded = str(payload)
        self.assertNotIn("PRIVATE_ANSWER_SENTINEL", encoded)
        return encoded

    def test_listening_script_reaches_solver_as_text_only(self):
        encoded = self._run({"source_kind": "listening_multiple_choice"}, "SOLVER_SCRIPT_SENTINEL")
        self.assertIn("SOLVER_SCRIPT_SENTINEL", encoded)
        self.assertIn("本题听力朗读稿", encoded)

    def test_nonlistening_private_script_is_never_forwarded(self):
        encoded = self._run({"source_kind": "reading_short_answer"}, "DO_NOT_FORWARD_SENTINEL")
        self.assertNotIn("DO_NOT_FORWARD_SENTINEL", encoded)

    def test_long_listening_script_echo_in_public_is_rejected(self):
        script = "A long generated dialogue with enough words to be considered a full listening script."
        question = {"prompt": [{"type": "text", "text": script}], "options": [], "children": []}
        self.assertTrue(script_leaked_in_public(script, question))


if __name__ == "__main__": unittest.main()
