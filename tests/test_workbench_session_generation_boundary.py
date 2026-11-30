"""Independent workbench sessions never route global-current commands."""
import unittest
from unittest.mock import Mock, patch

from services.api.routes import workbench_routes
from services.workbench import commands
from services.workbench.layout_workflow import freeze_layout_snapshot
from tests.workbench_locked_fixture import locked_layout_fixture


REASON = "当前独立会话尚未接通命题规格、规划与出卷流程。"


class WorkbenchSessionGenerationBoundaryTests(unittest.TestCase):
    def setUp(self):
        guard = patch("psycopg.connect", side_effect=AssertionError("database access forbidden"))
        guard.start()
        self.addCleanup(guard.stop)

    def test_independent_session_global_commands_are_rejected_before_services(self):
        session = {"exam_id": "session-independent", "spec_revision": None}
        cases = [
            ("plan", {}, "开始规划"), ("confirm_plan", {"plan_id": "p1"}, "确认蓝图"),
            ("generate", {}, "开始出卷"), ("update_spec", {"changes": {"title": "x"}}, "改规格"),
            ("update_question", {"question_id": "q1", "candidate": {}}, "改题"),
            ("review", {}, "检查试卷"), ("export", {}, "导出 PDF"),
            ("history_restore", {"job_id": "old-job"}, "恢复历史"),
        ]
        patches = [
            patch.object(commands.SpecService, "get_spec", side_effect=AssertionError("global spec read")),
            patch.object(commands.SpecService, "update_spec", side_effect=AssertionError("global spec write")),
            patch.object(commands.QuestionService, "get_candidate", side_effect=AssertionError("global question read")),
            patch.object(commands.QuestionService, "get_validation", side_effect=AssertionError("global review")),
            patch.object(commands.PlanningService, "start", side_effect=AssertionError("global plan")),
            patch.object(commands.BlueprintService, "confirm_blueprint", side_effect=AssertionError("global confirm")),
            patch.object(commands.GenerationJobService, "accept_job", side_effect=AssertionError("global generate")),
            patch.object(commands.GenerationJobService, "get_current_job", side_effect=AssertionError("global export")),
        ]
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
            for index, (operation, args, text) in enumerate(cases):
                with self.subTest(operation=operation):
                    status, summary, *_ = commands.execute(operation, args, text, session, f"cmd-{index}")
                    self.assertEqual(status, "REJECTED")
                    self.assertIn(REASON, summary)
                    self.assertIn("未触碰全局当前试卷", summary)

    def test_independent_capabilities_explain_generation_and_refuse_parse_export(self):
        session_id, job_id = "session-independent", "parse-job"
        data = {"session_id": session_id, "exam_id": session_id, "title": "Independent",
            "version": 3, "updated_at": "now", "state": {"task": {"id": job_id}},
            "messages": [], "files": []}
        job = {"job_id": job_id, "job_kind": "template_parse", "workbench_session_id": session_id,
            "status": "COMPLETED", "stage": "done"}
        repo = Mock(get=Mock(return_value=data), undoable=Mock(return_value=None))
        with patch("services.workbench.snapshot.WorkbenchRepository", return_value=repo), \
                patch("services.workbench.snapshot.PostgresJobRepository", return_value=Mock(get_by_job_id=Mock(return_value=job))), \
                patch("services.workbench.snapshot.SpecService.get_spec", return_value=None):
            snapshot = workbench_routes._snapshot(session_id)
        self.assertIsNone(snapshot["spec"])
        self.assertFalse(snapshot["capabilities"]["can_generate"])
        self.assertFalse(snapshot["capabilities"]["can_export"])
        self.assertIn("请在对话中补充", snapshot["capabilities"]["generation_reason"])

    def test_current_completed_generation_job_keeps_existing_generation_and_export_caps(self):
        data = {"session_id": "current", "exam_id": "current", "title": "Current", "version": 1,
            "updated_at": "now", "state": {"task": {"id": "generation-job"}}, "messages": [], "files": []}
        job = {"job_id": "generation-job", "exam_id": "current", "status": "COMPLETED", "slots": [{}]}
        repo = Mock(get=Mock(return_value=data), undoable=Mock(return_value=None))
        with patch("services.workbench.snapshot.WorkbenchRepository", return_value=repo), \
                patch("services.workbench.snapshot.PostgresJobRepository", return_value=Mock(get_by_job_id=Mock(return_value=job))), \
                patch("services.workbench.snapshot.SpecService.get_spec", return_value={}):
            snapshot = workbench_routes._snapshot("current")
        self.assertTrue(snapshot["capabilities"]["can_generate"])
        self.assertTrue(snapshot["capabilities"]["can_export"])
        self.assertIsNone(snapshot["capabilities"]["generation_reason"])

    def test_current_session_generation_commands_remain_connected(self):
        layout = locked_layout_fixture()
        structure = {"version": 1}
        session = {"session_id": "current", "exam_id": "current", "spec_revision": 9,
            "state": {"reference_layout": layout, "structure": structure}}
        with patch.object(commands.store, "get_spec_revision", return_value=9), \
                patch.object(commands.PlanningService, "start", return_value={"job_id": "plan-1", "status": "QUEUED"}) as plan, \
                patch.object(commands.GenerationJobService, "accept_job", return_value={"job_id": "gen-1", "status": "QUEUED"}) as generate:
            planned = commands.execute("plan", {}, "开始规划", session, "plan-id")
            generated = commands.execute("generate", {}, "生成试卷", session, "gen-id")
        self.assertEqual(planned[0], "PENDING")
        self.assertEqual(generated[0], "PENDING")
        plan.assert_called_once_with("plan-id", 9)
        generate.assert_called_once_with("current", reference_layout_snapshot=freeze_layout_snapshot(layout, structure),
            workbench_session_id="current")

    def test_independent_undo_cannot_reach_global_spec_or_question_actions(self):
        repository = Mock(get=Mock(return_value={"exam_id": "session-independent", "version": 3}))
        with self.assertRaisesRegex(RuntimeError, REASON):
            commands.apply_undo(repository, "session-independent", 3, {"kind": "spec"})


if __name__ == "__main__":
    unittest.main()
