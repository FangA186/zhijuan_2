"""An admission-stage upstream failure has no run id and may be safely retried."""
import unittest

from services.workbench.generation_retry_evidence import failure_evidence


class _NoCallTransport:
    def _request(self, *args, **kwargs):
        raise AssertionError("an unadmitted failure must not query a run")


def job():
    return {"job_id": "job-1", "status": "PARTIAL_FAILED", "workbench_session_id": "session-1",
            "generation_mode": "student_only", "spec_snapshot": {"generation_mode": "student_only"},
            "reference_layout_snapshot": {"mode": "native"}, "run_refs": {},
            "slots": [{"slot_id": "slot_001", "status": "FAIL",
                       "failure": {"code": "DSH_ADMISSION_EVENT_REJECTED_BEFORE_PROMPT", "phase": "author"}}]}


class UnadmittedRetryTests(unittest.TestCase):
    def test_unknown_upstream_failure_cannot_be_proven_unadmitted_by_missing_id(self):
        value=job(); value['slots'][0]['failure']['code']='HERMES_FAILED'
        with self.assertRaises(ValueError):failure_evidence(value,{},_NoCallTransport())
    def test_missing_run_is_accepted_only_for_authoring_failure_without_result(self):
        proofs = failure_evidence(job(), {}, _NoCallTransport())
        self.assertEqual(proofs[0]["kind"], "unadmitted_authoring_failure")
        self.assertEqual(proofs[0]["slot_id"], "slot_001")

    def test_existing_result_is_not_retried_blindly(self):
        with self.assertRaisesRegex(ValueError, "缺少受信原调用绑定"):
            failure_evidence(job(), {"slot_001": {"candidate": {}}}, _NoCallTransport())

    def test_non_authoring_failure_still_requires_a_run(self):
        value = job()
        value["slots"][0]["failure"] = {"code": "HERMES_FAILED", "phase": "solver"}
        with self.assertRaisesRegex(ValueError, "缺少受信原调用绑定"):
            failure_evidence(value, {}, _NoCallTransport())


if __name__ == "__main__":
    unittest.main()
