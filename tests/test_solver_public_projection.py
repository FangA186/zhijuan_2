"""The isolated solver accepts the public contract and group leaf answers only."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from services.hermes_adapter.isolation_gateway import (
    QUESTION_KEYS, QUESTION_METADATA_KEYS, validate_solver_run,
)
from reference_code.adapter_contract import RunRequest
from services.hermes_adapter.run_request import build_run_body


def public_group():
    group_id = "mg_sec_read_1"
    children = [{"local_id": f"q1.{index}", "kind": "short_answer",
                 "prompt": [{"type": "text", "text": "概括。"}], "options": [], "score_x100": 100,
                 "material_ids": [group_id], "children": [], "answer_space_lines": 2, "order": index,
                 "template_slot_id": f"sec_read:slot:{index}", "material_group_id": group_id}
                for index in (1, 2)]
    return {"local_id": "q1", "kind": "material_group", "prompt": [{"type": "text", "text": "材料"}],
            "options": [], "score_x100": 0, "material_ids": [group_id], "children": children,
            "answer_space_lines": 2, "section_id": "sec_read", "section_title": "一、阅读",
            "section_order": 1, "order": 1, "template_slot_id": group_id, "material_group_id": group_id}


def solver_body(question):
    return {"provider": "custom:totokens", "model": "gpt-5.6-sol",
            "model_options": {"reasoning_effort": "xhigh"}, "instructions": "Role: solver. Return JSON.",
            "input": json.dumps({"public_question": question}, ensure_ascii=False)}


class SolverPublicProjectionTests(unittest.TestCase):
    def test_group_metadata_matches_public_schema_and_unknown_keys_still_fail(self):
        root = Path(__file__).resolve().parents[1]
        schema = json.loads((root / "contracts/public-question.schema.json").read_text())
        self.assertEqual(set(schema["properties"]), QUESTION_KEYS | QUESTION_METADATA_KEYS)
        group = public_group()
        with patch.dict("os.environ", {"HERMES_SOLVER_MODEL_ID": "gpt-5.6-sol"}):
            self.assertEqual(validate_solver_run(solver_body(group)), group)
            unknown = copy.deepcopy(group)
            unknown["teacher_note"] = "forbidden extension"
            with self.assertRaisesRegex(ValueError, "unexpected question field"):
                validate_solver_run(solver_body(unknown))
            private = copy.deepcopy(group)
            private["children"][0]["rubric"] = [{"id": "answer"}]
            with self.assertRaisesRegex(ValueError, "private field rejected"):
                validate_solver_run(solver_body(private))

    def test_solver_run_builder_matches_narrow_gateway_contract(self):
        question = public_group()
        request = RunRequest("solver-123", "custom:totokens", "gpt-5.6-sol", "solver",
            {"skill_instructions": "Solve independently.", "input": {"public_question": question}},
            "blind_solver", "skill", "policy", 1, "", "isolated-local-generation")
        with patch.dict("os.environ", {"ZHIJUAN_GPT_MODEL_ID": "gpt-5.6-sol",
                                       "HERMES_SOLVER_MODEL_ID": "gpt-5.6-sol"}):
            body = build_run_body(request)
            self.assertEqual(validate_solver_run(body), question)
            invalid = dict(body, model_options={"reasoning_effort": "low", "tools": []})
            with self.assertRaisesRegex(ValueError, "invalid model options"):
                validate_solver_run(invalid)

    def test_group_solver_output_covers_each_public_leaf_id(self):
        from services.exam.question_review import blind_check

        group = public_group()
        answers = [{"local_question_id": leaf["local_id"], "derived_answer": f"答案{index}",
                    "selected_option_ids": []} for index, leaf in enumerate(group["children"], 1)]
        candidate = {"public": group, "private": {"answers": [
            {"local_question_id": leaf["local_id"], "accepted_answers": [{"value": f"答案{index}"}],
             "correct_option_ids": []} for index, leaf in enumerate(group["children"], 1)]}}

        class Context:
            adapter, spec, slot, local_id = object(), {}, {}, "q1"

            def run(self, role, payload, schema_name):
                self.request = (role, payload, schema_name)
                return {"derived_answer": json.dumps({"answers": answers}, ensure_ascii=False),
                        "selected_option_ids": [], "steps": []}

        context = Context()
        result = blind_check(context, candidate)
        self.assertEqual(context.request[0], "solver")
        self.assertEqual(set(context.request[1]), {"public_question"})
        self.assertEqual(context.request[1]["public_question"], group)
        self.assertEqual([child["local_question_id"] for child in result["children"]],
                         [leaf["local_id"] for leaf in group["children"]])
        self.assertTrue(all(child["match_reference"] is True for child in result["children"]))


if __name__ == "__main__":
    unittest.main()
