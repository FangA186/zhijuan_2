"""Settle final generation tokens only from complete native run receipts."""
import copy
import unittest

from services.api.job_run_events import apply_run_event, settled_token_total
from services.worker.jobs import run_job


def native_record(run_id, total, *, state="completed", partial=False):
    return {"run_id": run_id, "state": state, "native_status": "completed",
        "native_completed": True, "partial": partial, "output_valid": True,
        "usage": {"input_tokens": total - 2, "output_tokens": 2, "total_tokens": total}}


class MemoryRepository:
    def __init__(self):
        self.job = {"job_id": "job-settle", "exam_id": "current", "version": 1, "status": "QUEUED",
            "started_at": None, "spec_snapshot": {}, "spec_revision": 1, "revision": 1,
            "tokens_used": None, "tokens_used_known": None, "usage_status": "UNKNOWN", "run_refs": {},
            "slots": [{"slot_id": "slot-q1", "order": 1, "status": "PENDING"}], "logs": []}

    def get_by_job_id(self, job_id):
        return copy.deepcopy(self.job) if self.job["job_id"] == job_id else None

    def get(self, _exam_id):
        return copy.deepcopy(self.job)

    def replace(self, job, expected):
        if self.job["version"] != expected:
            raise RuntimeError("stale job version")
        self.job = copy.deepcopy({**job, "version": expected + 1})
        return copy.deepcopy(self.job)

    def results(self, _job_id):
        return []

    def record_run_event(self, job_id, slot_id, expected, event):
        if self.job["job_id"] != job_id or self.job["version"] != expected:
            raise RuntimeError("stale event version")
        slot = next(item for item in self.job["slots"] if item["slot_id"] == slot_id)
        apply_run_event(self.job, slot, event)
        self.job["version"] += 1
        return self.job["version"]

    def complete_slot(self, job_id, slot_id, expected, _candidate, _validation):
        if self.job["job_id"] != job_id or self.job["version"] != expected:
            raise RuntimeError("stale completion version")
        slot = next(item for item in self.job["slots"] if item["slot_id"] == slot_id)
        slot["status"] = "READY"
        self.job["completed_slots"] = 1
        self.job["version"] += 1


class GenerationUsageSettlementTests(unittest.TestCase):
    def test_worker_finalizes_only_the_sum_of_all_valid_native_receipts(self):
        repository = MemoryRepository()

        def generate(_local_id, _exam_id, *, task_refs, run_event, **_kwargs):
            for phase, total in (("author", 10), ("solver", 20), ("reviewer", 30)):
                ref = task_refs[phase]
                run_event({"event": "phase_started", "phase": phase, "attempt": 0, "task_ref": ref})
                run_event({"event": "hermes_run_admitted", "phase": phase, "attempt": 0,
                           "task_ref": ref, "run_id": f"run_{phase}"})
                run_event({"event": "completed", "phase": phase, "attempt": 0, "task_ref": ref,
                    "run_id": f"run_{phase}", "usage": {"input_tokens": total - 2,
                    "output_tokens": 2, "total_tokens": total}, "native_status": "completed",
                    "native_completed": True, "partial": False, "output_valid": True})
                if phase == "author":
                    run_event({"event": "candidate_checkpoint", "phase": phase, "attempt": 0,
                        "task_ref": ref, "checkpoint": {"checkpoint_id": "q1:author"}})
            return {"candidate": {}, "validation": {"overall_status": "PASS"}}

        run_job("job-settle", repository=repository, generate=generate)
        self.assertEqual(repository.job["status"], "COMPLETED")
        self.assertEqual(repository.job["tokens_used_known"], 60)
        self.assertEqual(repository.job["tokens_used"], 60)
        self.assertEqual(repository.job["usage_status"], "TOKENS_REPORTED")
        self.assertIsNone(repository.job.get("estimated_cost_cny"))

    def test_phase_started_without_admission_or_complete_usage_never_becomes_zero(self):
        job = {"status": "COMPLETED", "tokens_used_known": 30, "tokens_used": None,
            "usage_status": "PARTIAL_UNKNOWN", "run_refs": {"slot-q1": {
                "author": native_record("run_author", 30),
                "solver": {"state": "phase_started", "task_ref": "job:slot-q1:solver"}}}}
        self.assertIsNone(settled_token_total(job))
        job["run_refs"]["slot-q1"]["solver"] = native_record("run_solver", 10, partial=True)
        self.assertIsNone(settled_token_total(job))
        job["run_refs"]["slot-q1"]["solver"] = native_record("run_solver", 10)
        job["run_refs"]["slot-q1"]["solver"]["usage"].pop("output_tokens")
        self.assertIsNone(settled_token_total(job))

    def test_legacy_state_without_native_terminal_receipt_stays_unknown(self):
        job = {"status": "COMPLETED", "tokens_used_known": 30, "run_refs": {"slot-q1": {
            "author": {"run_id": "run_author", "state": "completed",
                "usage": {"input_tokens": 28, "output_tokens": 2, "total_tokens": 30}}}}}
        self.assertIsNone(settled_token_total(job))

    def test_failed_business_job_can_settle_if_every_native_run_usage_is_complete(self):
        job = {"status": "PARTIAL_FAILED", "tokens_used_known": 40,
            "run_refs": {"slot-q1": {"author": native_record("run_author", 40)}}}
        self.assertEqual(settled_token_total(job), 40)


if __name__ == "__main__":
    unittest.main()
