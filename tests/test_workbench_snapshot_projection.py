import unittest
from unittest.mock import Mock, patch

from services.workbench.snapshot import snapshot


class SnapshotProjectionTests(unittest.TestCase):
    def test_unknown_run_diagnostic_is_bound_to_phase_and_attempt_without_raw_failure(self):
        from services.workbench.progress import generation_diagnostics
        job = {"status": "RECONCILING", "slots": [{"slot_id": "s1", "status": "AUTHORING",
            "repair_attempt": 2, "failure": {"code": "HERMES_PROVIDER_RECONCILE", "phase": "author",
                "message": "PRIVATE_SENTINEL"}}], "run_refs": {"s1": {
                    "author": {"run_id": "run_old"}, "author:repair:2": {"run_id": "run_unknown"}}}}
        self.assertEqual(generation_diagnostics(job), {"error_code": "HERMES_PROVIDER_RECONCILE", "run_id": "run_unknown"})
        self.assertNotIn("PRIVATE", str(generation_diagnostics(job)))
        job["slots"][0]["failure"]["code"] = "not a safe diagnostic: PRIVATE"
        self.assertNotIn("error_code", generation_diagnostics(job))

    def test_live_generation_phase_uses_metadata_without_activity_text(self):
        from services.workbench.snapshot import _safe_job_feedback
        job = {"status": "RUNNING", "slots": [{"slot_id": "s1", "status": "AUTHORING",
            "child_slots": [{}, {}, {}]}], "activity": [{"slot_id": "s1", "role": "solver",
                "message": "PRIVATE_LISTENING_SENTINEL", "data": {"output": "PRIVATE_ANSWER_SENTINEL"}}]}
        feedback = _safe_job_feedback(job, {"completed_questions": 0, "total_questions": 3}, "generation")
        self.assertEqual(feedback["message"], "正在独立盲解：第 1/1 组（3 道题）。")
        self.assertNotIn("PRIVATE", str(feedback))
        job["status"] = "COMPLETED"
        self.assertNotIn("独立盲解", _safe_job_feedback(job, {}, "generation")["message"])

    def test_generation_without_native_stage_has_safe_stage_timestamps_and_leaf_counts(self):
        session = {"session_id": "s1", "exam_id": "s1", "title": "试卷", "version": 4,
            "updated_at": "2026-10-12T09:00:00+00:00",
            "state": {"task": {"id": "job-1", "stage": "generation"},
                "workflow": {"stage": "generating", "summary": "生成中", "authorization": "secret",
                    "draft": {"subject_label": "答案不应投影"}}}, "messages": [], "files": []}
        repo = Mock(get=Mock(return_value=session), undoable=Mock(return_value=None))
        job = {"job_id": "job-1", "job_kind": "generation", "status": "RUNNING", "version": 6,
            "updated_at": "2026-10-12T09:02:00+00:00", "started_at": "2026-10-12T09:01:00+00:00",
            "completed_slots": 1, "total_slots": 2, "slots": [
                {"status": "READY", "child_slots": [{"status": "READY"}, {"status": "READY"}]},
                {"status": "PENDING"}], "spec_snapshot": {"sections": [{"id": "s1"}, {"id": "s2"}]}}
        with patch("services.workbench.snapshot.WorkbenchRepository", return_value=repo), \
                patch("services.workbench.snapshot.PostgresJobRepository",
                    return_value=Mock(get_by_job_id=Mock(return_value=job))), \
                patch("services.workbench.snapshot.SpecService.get_spec", return_value={}):
            view = snapshot("s1")
        self.assertEqual(view["task"]["stage"], "generation")
        self.assertEqual(view["task"]["completed_questions"], 2)
        self.assertEqual(view["task"]["total_questions"], 3)
        self.assertEqual(view["task"]["feedback"]["started_at"], job["started_at"])
        self.assertEqual(view["task"]["feedback"]["section_count"], 2)
        self.assertNotIn("authorization", view["workflow"])
        self.assertNotIn("draft", view["workflow"])

    def test_raw_failure_text_is_not_projected(self):
        session = {"session_id": "s1", "exam_id": "s1", "title": "试卷", "version": 4,
            "updated_at": "now", "state": {"task": {"id": "job-1", "stage": "generation"},
                "workflow": {"stage": "failed", "summary": "生成失败"}}, "messages": [], "files": []}
        repo = Mock(get=Mock(return_value=session), undoable=Mock(return_value=None))
        job = {"job_id": "job-1", "job_kind": "generation", "status": "FAILED",
            "error": "PRIVATE_QUESTION_SENTINEL", "slots": []}
        with patch("services.workbench.snapshot.WorkbenchRepository", return_value=repo), \
                patch("services.workbench.snapshot.PostgresJobRepository",
                    return_value=Mock(get_by_job_id=Mock(return_value=job))), \
                patch("services.workbench.snapshot.SpecService.get_spec", return_value={}):
            view = snapshot("s1")
        self.assertEqual(view["task"]["error"], "出卷任务未能完成；不会自动重发模型请求。")
        self.assertNotIn("PRIVATE_QUESTION_SENTINEL", str(view))


if __name__ == "__main__": unittest.main()
