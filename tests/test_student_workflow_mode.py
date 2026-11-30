import unittest
from services.exam.generation_mode import generation_mode, validate_job_mode, verify_mode_replay
from services.exam.job_contracts import AcceptError
from services.workbench.student_workflow import mode_matches
from services.workbench.generation_workflow import GenerationWorkflowService


class StudentWorkflowModeTests(unittest.TestCase):
    def test_legacy_missing_mode_remains_full(self):
        self.assertEqual(validate_job_mode({"spec_snapshot": {}}), "full")
        self.assertTrue(mode_matches({}, job={"spec_snapshot": {}}))
        self.assertFalse(mode_matches({"generation_mode": "student_only"}, job={"spec_snapshot": {}}))

    def test_mutated_snapshot_and_plan_modes_fail_closed(self):
        with self.assertRaises(ValueError):
            validate_job_mode({"spec_snapshot": {"generation_mode": "student_only"}})
        with self.assertRaises(ValueError):
            validate_job_mode({"generation_mode": "student_only",
                "spec_snapshot": {"generation_mode": "student_only"},
                "plan_snapshot": {"canonical_spec": {"generation_mode": "full"}}})

    def test_replay_cannot_reinterpret_old_paid_job(self):
        with self.assertRaises(AcceptError):
            verify_mode_replay({"spec_snapshot": {}}, {"generation_mode": "student_only"})

    def test_pending_workflow_cannot_be_resubmitted_or_change_mode(self):
        session = {"exam_id": "s1", "state": {"workflow": {
            "stage": "reconciling", "authorization": "old", "generation_job_id": "j1"}}}
        with self.assertRaisesRegex(ValueError, "不会重新提交"):
            GenerationWorkflowService.advance(None, session, "new", {"authorize_generation": True}, "生成试卷")

    def test_invalid_mode_rejected(self):
        with self.assertRaises(ValueError): generation_mode({"generation_mode": "answers"})
