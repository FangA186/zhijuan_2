import copy
import unittest
from unittest.mock import patch

from services.workbench import generation_reconcile


class FakeRepository:
    def __init__(self, session):
        self.session = session
        self.saved = None
    def pending_generation_workflows(self, limit): return [self.session["session_id"]]
    def get(self, _session_id): return copy.deepcopy(self.session)
    def save_workflow(self, session_id, expected_version, workflow, **kwargs):
        self.saved = (session_id, expected_version, copy.deepcopy(workflow), kwargs)


class GenerationReconcileSafetyTests(unittest.TestCase):
    def _session(self, version=7):
        return {"session_id": "s1", "exam_id": "s1", "version": version,
            "state": {"workflow": {"stage": "generating", "plan_id": "p1",
                "generation_job_id": "j1", "summary": "生成中"}}}

    def test_render_exception_records_failed_stage_from_unchanged_baseline(self):
        repo = FakeRepository(self._session())
        def fail(session, workflow, workbench):
            workflow["stage"] = "rendering"
            raise RuntimeError("local render failure")
        with patch.object(generation_reconcile, "_render", side_effect=fail):
            count = generation_reconcile.reconcile_workbench_generation(repository=repo)
        self.assertEqual(count, 1)
        self.assertEqual(repo.saved[1], 7)
        self.assertEqual(repo.saved[2]["stage"], "failed")
        self.assertEqual(repo.saved[2]["failed_stage"], "rendering")
        self.assertIn("不会重新调用模型", repo.saved[3]["assistant_message"]["text"])

    def test_conflict_with_newer_session_does_not_overwrite_workflow(self):
        original = self._session()
        repo = FakeRepository(original)
        newer = self._session(version=8)
        newer["state"]["workflow"]["stage"] = "completed"
        repo.get = lambda _session_id: copy.deepcopy(newer)
        def fail(session, workflow, workbench):
            workflow["stage"] = "rendering"
            raise RuntimeError("stale render")
        with patch.object(generation_reconcile, "_render", side_effect=fail):
            count = generation_reconcile.reconcile_workbench_generation(repository=repo)
        self.assertEqual(count, 0)
        self.assertIsNone(repo.saved)

    def test_reconciling_generation_render_failure_remains_local_retry(self):
        session = self._session()
        session["state"]["workflow"]["stage"] = "reconciling"
        repo = FakeRepository(session)
        with patch.object(generation_reconcile, "_render", side_effect=RuntimeError("PDF write")):
            generation_reconcile.reconcile_workbench_generation(repository=repo)
        self.assertEqual(repo.saved[2]["failed_stage"], "rendering")
        self.assertIn("不会重新调用模型", repo.saved[3]["assistant_message"]["text"])


if __name__ == "__main__": unittest.main()
