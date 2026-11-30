import copy
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

from reference_code.adapter_contract import RunResult
from services.template_search import worker


class Jobs:
    def __init__(self):
        now = datetime.now(timezone.utc)
        self.job = {"job_id": str(uuid4()), "job_kind": "template_search", "status": "QUEUED", "version": 1,
            "deadline_utc": (now + timedelta(seconds=90)).isoformat(), "activity": [], "usage": {},
            "usage_status": "unknown", "stop_requested": False}
        self.jobs = self
        self.claims = 0
        self.tool_calls = []

    def get(self, job_id):
        return copy.deepcopy(self.job) if self.job["job_id"] == job_id else None

    def claim(self, job_id):
        if self.job["status"] != "QUEUED":
            return None
        self.claims += 1
        self.job.update(status="RUNNING", version=self.job["version"] + 1)
        return self.get(job_id)

    def replace(self, job, expected_version, **_kwargs):
        if self.job["version"] != expected_version:
            raise RuntimeError("changed")
        updated = copy.deepcopy(job)
        updated["version"] = expected_version + 1
        self.job = updated
        return self.get(job["job_id"])

    def seal(self, job_id, reason):
        if self.job["status"] == "RUNNING":
            self.job.update(status="RECONCILING", version=self.job["version"] + 1, seal_reason=reason)
        return self.get(job_id)

    def calls(self, _job_id):
        return list(self.tool_calls)


class Runtime:
    def __init__(self, result, native_completion=False):
        self.result = result
        self.native_completion = native_completion
        self.runs, self.releases = 0, []
        self.reconciled_state = None

    def require_isolated_profile(self):
        pass

    def run(self, job, emit_event, _cancelled):
        self.runs += 1
        emit_event({"event": "hermes_run_admitted", "run_id": "run_test"})
        if self.native_completion:
            emit_event({"event": "hermes_run_completed", "run_id": "run_test", "usage": self.result.usage,
                        "native_status": "completed", "native_completed": True,
                        "partial": False, "output_valid": self.result.status == "SUCCEEDED"})
        return self.result

    def release(self, job_id):
        self.releases.append(job_id)

    def stop_job(self, _job_id, _run_id):
        pass

    def get_run(self, _job_id, _run_id):
        return self.reconciled_state


# Retained historical reconciliation with a test-only override, never production search admission.
@patch('services.template_search.policy.SEARCH_ENABLED', True)
class TemplateSearchWorkerTests(unittest.TestCase):
    def execute(self, jobs, runtime, candidates=None):
        if candidates is None:
            candidates = [{}]
        with patch.object(worker, "TemplateSearchJobRepository", return_value=jobs), \
                patch.object(worker, "TemplateRepository", return_value=MagicMock(search_candidates=lambda *_: candidates)):
            worker.run_search_job(jobs.job["job_id"], repository=MagicMock(), runtime=runtime)

    def test_terminal_run_releases_only_after_job_is_sealed_and_completed(self):
        jobs, runtime = Jobs(), Runtime(RunResult("SUCCEEDED", {}, (), {"input_tokens": 1}, None))
        self.execute(jobs, runtime)
        self.assertEqual(jobs.job["status"], "COMPLETED")
        self.assertEqual(runtime.releases, [jobs.job["job_id"]])
        self.assertEqual(jobs.claims, 1)

    def test_unknown_run_stays_reconciling_and_keeps_lease(self):
        usage = {"input_tokens": 12, "output_tokens": 3}
        jobs, runtime = Jobs(), Runtime(RunResult("UNKNOWN", None, (), usage, "HERMES_STATUS_UNKNOWN"))
        self.execute(jobs, runtime)
        self.assertEqual(jobs.job["status"], "RECONCILING")
        self.assertEqual(runtime.releases, [])
        self.assertEqual(jobs.job["hermes_run_id"], "run_test")
        self.assertEqual(jobs.job["error_code"], "HERMES_STATUS_UNKNOWN")
        self.assertEqual(jobs.job["usage"], {"hermes": usage})
        self.assertEqual(jobs.job["usage_status"], "reported")

    def test_failed_run_preserves_error_code_and_reported_usage(self):
        usage = {"input_tokens": 46281, "output_tokens": 1100}
        code = "HERMES_OUTPUT_INVALID:JSONDecodeError:L1:C1"
        jobs, runtime = Jobs(), Runtime(RunResult("FAILED", None, (), usage, code), native_completion=True)
        self.execute(jobs, runtime)
        self.assertEqual(jobs.job["status"], "FAILED")
        self.assertEqual(jobs.job["hermes_status"], "FAILED")
        self.assertEqual(jobs.job["error_code"], code)
        self.assertEqual(jobs.job["usage"], {"hermes": usage})
        self.assertEqual(jobs.job["usage_status"], "reported")
        self.assertTrue(any(item["event"] == "run.completed" for item in jobs.job["activity"]))
        self.assertEqual(runtime.releases, [jobs.job["job_id"]])

    def test_final_prose_cannot_create_candidate_without_persisted_complete_template(self):
        claimed = {"candidate_ids": ["model-invented-id"], "summary": "已找到完整试卷"}
        jobs, runtime = Jobs(), Runtime(RunResult("SUCCEEDED", claimed, (), {}, None))
        self.execute(jobs, runtime, candidates=[])
        self.assertEqual(jobs.job["status"], "COMPLETED")
        self.assertIn("未找到地区可核对且完整可预览的原卷", jobs.job["error"])
        self.assertEqual(jobs.job["usage_status"], "unknown")

    def test_unsettled_tool_call_cannot_be_released_as_success(self):
        jobs, runtime = Jobs(), Runtime(RunResult("SUCCEEDED", {}, (), {}, None))
        jobs.tool_calls = [{"kind": "read", "status": "STARTED"}]
        with patch.object(worker.time, "monotonic", side_effect=[0, 3]), patch.object(worker.time, "sleep"):
            self.execute(jobs, runtime, candidates=[{}])
        self.assertEqual(jobs.job["status"], "RECONCILING")
        self.assertEqual(runtime.releases, [])

    def test_cancel_reconciliation_persists_usage_from_terminal_gateway_state(self):
        jobs, runtime = Jobs(), Runtime(RunResult("UNKNOWN", None, (), {}, "HERMES_STOP_PENDING"))
        job_id = jobs.job["job_id"]
        jobs.claim(job_id)
        jobs.job.update(hermes_run_id="run_test", stop_requested=True)
        worker._record_run_result(jobs, job_id, runtime.result)
        runtime.reconciled_state = {"status": "cancelled", "usage": {"input_tokens": 20, "output_tokens": 4}}
        worker._stop_and_reconcile(jobs, runtime, jobs.get(job_id), jobs.calls(job_id))
        self.assertEqual(jobs.job["status"], "CANCELLED")
        self.assertEqual(jobs.job["usage"], {"hermes": runtime.reconciled_state["usage"]})
        self.assertEqual(jobs.job["usage_status"], "reported")
        self.assertEqual(jobs.job["hermes_reconciled_status"], "cancelled")
        self.assertEqual(jobs.job["error_code"], "HERMES_STOP_PENDING")

    def test_cancel_reconciliation_without_gateway_usage_stays_unknown(self):
        jobs, runtime = Jobs(), Runtime(RunResult("UNKNOWN", None, (), {}, "HERMES_STOP_PENDING"))
        job_id = jobs.job["job_id"]
        jobs.claim(job_id)
        jobs.job.update(hermes_run_id="run_test", stop_requested=True)
        runtime.reconciled_state = {"status": "cancelled"}
        worker._stop_and_reconcile(jobs, runtime, jobs.get(job_id), jobs.calls(job_id))
        self.assertEqual(jobs.job["usage"], {})
        self.assertEqual(jobs.job["usage_status"], "unknown")
        self.assertEqual(jobs.job["hermes_reconciled_status"], "cancelled")

    def test_redelivered_terminal_job_does_not_start_a_second_run(self):
        jobs, runtime = Jobs(), Runtime(RunResult("SUCCEEDED", {}, (), {}, None))
        self.execute(jobs, runtime)
        self.execute(jobs, runtime)
        self.assertEqual(runtime.runs, 1)
        self.assertEqual(jobs.claims, 1)


if __name__ == "__main__":
    unittest.main()
