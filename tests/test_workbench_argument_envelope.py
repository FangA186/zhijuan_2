"""Repair only the complete, misplaced workflow envelope; never infer values."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from services.hermes_adapter.workbench_arguments import decode_workbench_arguments
from services.hermes_adapter.final_payload import decode_final_payload
from services.workbench.command_worker import _execute_result


class WorkbenchArgumentEnvelopeTests(unittest.TestCase):
    def test_known_complete_envelope_keeps_every_value(self):
        prefix = {"changes": {"grade_label": "九年级", "duration_minutes": 90},
            "english_config": {"active_vocab_images": [{"filename": "page.jpg"}], "is_vocab_customized": True}}
        flags = {"confirm_template": True, "authorize_generation": False, "retry_render": False}
        text = json.dumps(prefix) + "," + json.dumps(flags)[1:]
        result = decode_workbench_arguments(text, "advance_workflow")
        self.assertEqual(result, {"changes": {**prefix["changes"], "english_config": prefix["english_config"]}, **flags})

    def test_top_level_sidecar_is_normalized_without_shadowing(self):
        source = {"changes": {}, "english_config": {"is_vocab_customized": True}}
        self.assertEqual(decode_workbench_arguments(json.dumps(source), "advance_workflow"),
            {"changes": {"english_config": {"is_vocab_customized": True}}})
        source["changes"]["english_config"] = {}
        with self.assertRaises(ValueError):
            decode_workbench_arguments(json.dumps(source), "advance_workflow")

    def test_truncation_unknown_or_non_boolean_trailer_never_repaired(self):
        for text in ('{"changes":{}} ,"authorize_generation":true}',
            '{"changes":{}} ,"confirm_template":true,"authorize_generation":"true","retry_render":false}',
            '{"changes":{}} ,"confirm_template":true,"authorize_generation":true,"retry_render":false,"publish":true}',
            '{"changes":{}} ,"confirm_template":true,"authorize_generation":true,"authorize_generation":false,"retry_render":false}',
            '{"changes":{}} ,"confirm_template":true,"authorize_generation":true,"retry_render":false} trailing',
            '{"changes":{', '{"changes":{},"changes":{"duration_minutes":999}}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                decode_workbench_arguments(text, "advance_workflow")

    def test_decoded_normalized_arguments_reach_actual_executor(self):
        arguments = '{"changes":{},"english_config":{"is_vocab_customized":true}},"confirm_template":true,"authorize_generation":false,"retry_render":false}'
        payload, error = decode_final_payload(SimpleNamespace(role="workbench_command"),
            {"output": json.dumps({"operation": "advance_workflow", "reply": "",
                "arguments_json": arguments})})
        self.assertIsNone(error)
        with patch("services.workbench.command_worker.WorkbenchRepository"), \
                patch("services.workbench.command_worker._finish"), \
                patch("services.workbench.command_worker.execute", return_value=("APPLIED", "saved")) as execute:
            repo = SimpleNamespace(get_by_job_id=lambda *_: None, replace=lambda *_: None)
            _execute_result(repo, {"teacher_text": "确认模板，先不生成", "message_id": "m1", "job_id": "j1"}, {}, payload)
        self.assertEqual(execute.call_args.args[1], {"changes": {"english_config": {"is_vocab_customized": True}},
            "confirm_template": True, "authorize_generation": False, "retry_render": False})

    def test_repair_is_not_applied_to_other_operations(self):
        text = '{"changes":{}},"confirm_template":true,"authorize_generation":true,"retry_render":false}'
        with self.assertRaises(ValueError):
            decode_workbench_arguments(text, "undo")


if __name__ == "__main__":
    unittest.main()
