"""Workbench native output must use the live command contract."""
import json
import unittest
from types import SimpleNamespace

from services.hermes_adapter.final_payload import decode_final_payload
from services.hermes_adapter.schema_validator import load_schema


class WorkbenchFinalPayloadTests(unittest.TestCase):
    def decode(self, payload):
        return decode_final_payload(SimpleNamespace(role="workbench_command"),
            {"output": json.dumps(payload), "status": "completed", "completed": True})

    def test_every_declared_operation_is_accepted_including_workflow_and_undo(self):
        for operation in load_schema("workbench-command-v1.schema.json")["properties"]["operation"]["enum"]:
            with self.subTest(operation=operation):
                payload = {"operation": operation, "reply": "", "arguments_json": "{}"}
                actual, error = self.decode(payload)
                self.assertIsNone(error)
                self.assertEqual(actual, payload)

    def test_undeclared_operation_and_extra_fields_are_rejected(self):
        base = {"operation": "advance_workflow", "reply": "", "arguments_json": "{}"}
        for payload in ({**base, "operation": "publish"}, {**base, "unexpected": True},
                        {key: value for key, value in base.items() if key != "reply"}):
            self.assertIsNotNone(self.decode(payload)[1])

    def test_arguments_must_be_a_json_object(self):
        for arguments in ("[]", "null", "not-json"):
            self.assertIsNotNone(self.decode({"operation": "advance_workflow",
                "reply": "", "arguments_json": arguments})[1])


if __name__ == "__main__":
    unittest.main()
