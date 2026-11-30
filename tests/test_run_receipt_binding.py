"""Native usage receipts must bind admission and never inherit terminal flags."""
import copy
import unittest

from services.api.job_run_events import apply_run_event, settled_token_total


class RunReceiptBindingTests(unittest.TestCase):
    def fixture(self):
        slot = {"slot_id": "slot-q1", "repair_attempt": 0}
        job = {"job_id": "job-receipt", "slots": [slot], "status": "COMPLETED"}
        event = {"phase": "author", "attempt": 0, "task_ref": "job-receipt:slot-q1:author"}
        apply_run_event(job, slot, {**event, "event": "phase_started"})
        apply_run_event(job, slot, {**event, "event": "hermes_run_admitted", "run_id": "run_admitted"})
        receipt = {**event, "event": "completed", "run_id": "run_admitted",
                   "native_status": "completed", "native_completed": True, "partial": False,
                   "usage": {"input_tokens": 8, "output_tokens": 2, "total_tokens": 10}}
        return job, slot, receipt

    def test_other_or_missing_run_id_is_rejected_before_mutation(self):
        for run_id in ("run_other", None):
            job, slot, receipt = self.fixture()
            before = copy.deepcopy(job)
            with self.subTest(run_id=run_id), self.assertRaises(ValueError):
                apply_run_event(job, slot, {**receipt, "run_id": run_id})
            self.assertEqual(job, before)

    def test_receipt_without_admission_is_rejected(self):
        job, slot, receipt = self.fixture()
        job["run_refs"]["slot-q1"]["author"].pop("run_id")
        with self.assertRaises(ValueError):
            apply_run_event(job, slot, receipt)

    def test_incomplete_receipt_does_not_inherit_previous_terminal_flags(self):
        job, slot, receipt = self.fixture()
        apply_run_event(job, slot, receipt)
        self.assertEqual(settled_token_total(job), 10)
        incomplete = {key: value for key, value in receipt.items()
                      if key not in {"native_status", "native_completed", "partial"}}
        apply_run_event(job, slot, incomplete)
        self.assertIsNone(settled_token_total(job))

    def test_conflicting_total_or_duplicate_native_run_cannot_settle(self):
        job, slot, receipt = self.fixture()
        receipt["usage"]["total_tokens"] = 20
        apply_run_event(job, slot, receipt)
        self.assertIsNone(settled_token_total(job))
        receipt["usage"]["total_tokens"] = 10
        apply_run_event(job, slot, receipt)
        job["run_refs"]["slot-q1"]["solver"] = copy.deepcopy(job["run_refs"]["slot-q1"]["author"])
        job["tokens_used_known"] = 20
        self.assertIsNone(settled_token_total(job))
