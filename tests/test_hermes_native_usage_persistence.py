"""Persist native usage without claiming that invalid output succeeded."""
import unittest

from reference_code.adapter_contract import RunResult
from services.api.job_run_events import apply_run_event
from services.exam.generation_context import GenerationContext, GenerationFailure


class _InvalidCompletedAdapter:
    def __init__(self, usage, error_code):
        self.usage, self.error_code = usage, error_code

    def run_stage(self, request, emit_event, _cancelled):
        emit_event({"event": "hermes_run_admitted", "task_ref": request.task_ref, "run_id": "run_native_invalid"})
        emit_event({"event": "hermes_run_completed", "task_ref": request.task_ref,
            "run_id": "run_native_invalid", "usage": self.usage, "native_status": "completed",
            "native_completed": True, "partial": False, "output_valid": False,
            "decode_error_code": self.error_code})
        return RunResult("FAILED", None, (), self.usage, self.error_code)


class NativeUsagePersistenceTests(unittest.TestCase):
    def test_invalid_final_payload_keeps_usage_without_marking_business_success(self):
        usage = {"input_tokens": 23, "output_tokens": 7, "total_tokens": 30, "cache_read_tokens": 5}
        error_code = "HERMES_OUTPUT_INVALID:JSONDecodeError:L1:C1"
        job = {"job_id": "job1", "status": "RUNNING", "usage_status": "UNKNOWN", "tokens_used": None,
               "tokens_used_known": None, "run_refs": {}}
        slot = {"slot_id": "slot_q02", "status": "AUTHORING", "repair_attempt": 0}

        def persist(event):
            apply_run_event(job, slot, event)

        refs = {"author": "job1:slot_q02:author", "solver": "job1:slot_q02:solver",
                "reviewer": "job1:slot_q02:reviewer"}
        context = GenerationContext(_InvalidCompletedAdapter(usage, error_code), {"subject": "math"},
            slot, "q02", "exam1", refs, persist, lambda: False)
        context.reserve_repair()
        context.reserve_repair()
        with self.assertRaises(GenerationFailure) as caught:
            context.run("author", {}, "candidate")

        record = job["run_refs"]["slot_q02"]["author:repair:2"]
        self.assertEqual(caught.exception.status, "FAILED")
        self.assertEqual(str(caught.exception), error_code)
        self.assertEqual(context.usage[refs["author"] + ":repair:2"], usage)
        self.assertEqual(record["run_id"], "run_native_invalid")
        self.assertEqual(record["state"], "completed")
        self.assertEqual(record["native_status"], "completed")
        self.assertTrue(record["native_completed"])
        self.assertFalse(record["partial"])
        self.assertFalse(record["output_valid"])
        self.assertEqual(record["usage"], usage)
        self.assertEqual(job["tokens_used_known"], 30)
        self.assertIsNone(job["tokens_used"])
        self.assertEqual(job["usage_status"], "PARTIAL_UNKNOWN")
        self.assertEqual(job["status"], "RUNNING")
        self.assertEqual(slot["status"], "AUTHORING")


if __name__ == "__main__":
    unittest.main()
