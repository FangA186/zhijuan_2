import unittest
from unittest.mock import Mock, patch

from services.workbench.generation_workflow import (
    GenerationWorkflowService, explicit_generation, missing_requirements,
)


class MemoryRepository:
    def __init__(self): self.saved = None
    def save_workflow(self, session_id, version, workflow):
        self.saved = (session_id, version, workflow)
        return version + 1


class GenerationWorkflowHelperTests(unittest.TestCase):
    def test_authorization_requires_positive_teacher_text(self):
        self.assertTrue(explicit_generation("信息齐了，请生成试卷"))
        self.assertTrue(explicit_generation("确认模板，生成试卷，不生成音频"))
        self.assertTrue(explicit_generation("不要再加按钮，生成试卷"))
        self.assertFalse(explicit_generation("先不生成，等我确认后再生成试卷"))
        self.assertFalse(explicit_generation("不要生成试卷，先解释规格"))
        self.assertFalse(explicit_generation("先不生成，继续问我范围"))
        self.assertFalse(explicit_generation("继续"))
        self.assertFalse(explicit_generation("修改命题范围为Unit1–3"))

    def test_audio_negation_does_not_revoke_paper_intent_but_bare_negative_does(self):
        from services.workbench.workflow_policy import negative_generation_request
        self.assertFalse(negative_generation_request("生成试卷，不生成音频"))
        self.assertTrue(negative_generation_request("先不生成，先解释规格"))
        self.assertTrue(negative_generation_request("暂不出卷，先补充教材范围"))

    def test_missing_items_never_invent_session_values(self):
        missing = missing_requirements({}, confirmed=False)
        self.assertIn("目标省市", missing)
        self.assertIn("教材", missing)
        self.assertIn("考试时长", missing)
        self.assertIn("确认本会话上传的模板结构", missing)

    def test_partial_intent_is_durable_and_does_not_touch_current_store(self):
        repo = MemoryRepository()
        session = {"session_id": "session-a", "exam_id": "session-a", "version": 3,
            "state": {}, "structure": {}, "files": []}
        result = GenerationWorkflowService.advance(repo, session, "message-a",
            {"changes": {"stage_year": 2, "grade_label": "二年级"}, "authorize_generation": True},
            "请生成试卷，二年级")
        self.assertEqual(result[0], "APPLIED")
        self.assertEqual(repo.saved[0:2], ("session-a", 3))
        self.assertEqual(repo.saved[2]["authorization"], "message-a")
        self.assertEqual(repo.saved[2]["stage"], "specification")
        self.assertIn("目标省市", result[1])
        followup_session = {**session, "version": 4,
            "state": {"workflow": repo.saved[2], "structure": {}}}
        with patch("services.exam.planning_service.PlanningService.start") as plan:
            GenerationWorkflowService.advance(repo, followup_session, "message-b", {},
                "先不生成，先解释规格")
        plan.assert_not_called()
        self.assertNotIn("authorization", repo.saved[2])

    def test_spec_projection_preserves_teacher_scope_and_ref_whitelist(self):
        draft = {"title": "练习", "curriculum_system": "课程标准", "region": {},
            "stage": "junior", "stage_year": 1, "grade_label": "七年级", "subject_code": "en",
            "subject_label": "英语", "textbook": "Book", "module": "Unit 1",
            "material_id": "book-1", "purpose": "practice", "duration_minutes": 40,
            "taught_scope": {"topics": ["Unit 1"], "excluded_topics": ["Unit 2"],
                "permitted_methods": ["词汇辨析"], "scope_confirmed": True},
            "sections": [{"id": "s1", "title": "选择题", "question_type": "single_choice",
                "count": 1, "score_each_x100": 100, "item_scores_x100": [100],
                "total_score_x100": 100, "topics": ["Unit 1"]}],
            "confirmed_template": {"template_id": "t", "template_version": 2,
                "structure_version": 3, "confirmation_id": "c", "target_region": {},
                "curriculum": {"private": "do-not-copy"}},
            "curriculum": {"textbook_title": "Book", "textbook_id": "book-1", "volume": "Unit 1",
                "stage_code": "junior", "subject_id": "en", "subject": "英语", "grade": "七年级"}}
        spec = GenerationWorkflowService._build_spec(draft, draft["confirmed_template"])
        self.assertEqual(spec["taught_scope"]["excluded_topics"], ["Unit 2"])
        self.assertEqual(spec["taught_scope"]["permitted_methods"], ["词汇辨析"])
        self.assertNotIn("curriculum", spec)
        self.assertEqual(set(spec["confirmed_template"]), {"template_id", "template_version",
            "structure_version", "confirmation_id", "target_region"})

    def test_completed_workflow_does_not_reuse_old_authorization_on_negative_followup(self):
        repo = MemoryRepository()
        confirmation = {"template_id": "t", "template_version": 1, "structure_version": 1,
            "confirmation_id": "c", "target_region": {}}
        draft = {"title": "练习", "curriculum_system": "课程标准", "region": {}, "stage": "junior",
            "stage_year": 1, "grade_label": "七年级", "subject_code": "zh", "subject_label": "语文",
            "textbook": "Book", "module": "Unit 1", "material_id": "book", "purpose": "practice",
            "duration_minutes": 40, "taught_scope": {"topics": ["Unit 1"], "excluded_topics": [],
                "permitted_methods": [], "scope_confirmed": True}, "sections": [{"id": "s1", "title": "一", 
                "question_type": "short_answer", "count": 1, "score_each_x100": 100,
                "item_scores_x100": [100], "total_score_x100": 100, "topics": ["Unit 1"]}],
            "curriculum": {"textbook_title": "Book", "textbook_id": "book", "volume": "Unit 1",
                "stage_code": "junior", "subject_id": "zh", "subject": "语文", "grade": "七年级"}}
        workflow = {"stage": "completed", "authorization": "old-intent", "draft": draft,
            "confirmed_template": confirmation, "spec_revision": 2}
        session = {"session_id": "session-a", "exam_id": "session-a", "version": 4,
            "state": {"workflow": workflow, "structure": {"template_id": "t"}},
            "structure": {"template_id": "t"}, "files": []}
        selected = {**confirmation, "exam_id": "session-a"}
        state = Mock(get_spec_revision=Mock(return_value=2))
        with patch("services.template_search.service.TemplateService.get_current_selection", return_value=selected), \
                patch("services.workbench.generation_workflow.missing_requirements", return_value=[]), \
                patch("services.workbench.generation_workflow.SpecService.update_spec"), \
                patch("services.workbench.generation_workflow.store_for_exam", return_value=state), \
                patch("services.exam.planning_service.PlanningService.start") as plan:
            result = GenerationWorkflowService.advance(repo, session, "followup", {},
                "不要生成试卷，先解释规格")
        plan.assert_not_called()
        self.assertEqual(result[0], "APPLIED")
        self.assertNotIn("authorization", repo.saved[2])

    def test_completed_workflow_does_not_reuse_authorization_on_non_generation_followup(self):
        repo = MemoryRepository()
        session = {"session_id": "session-a", "exam_id": "session-a", "version": 2,
            "state": {"workflow": {"stage": "completed", "authorization": "old-intent", "draft": {}}},
            "structure": {}, "files": []}
        with patch("services.workbench.generation_workflow.missing_requirements", return_value=["目标省市"]), \
                patch("services.exam.planning_service.PlanningService.start") as plan:
            GenerationWorkflowService.advance(repo, session, "followup", {}, "先解释规格")
        plan.assert_not_called()
        self.assertNotIn("authorization", repo.saved[2])

    def _derived_field_context(self):
        confirmation = {"template_id": "t", "template_version": 1, "structure_version": 1,
            "confirmation_id": "c", "target_region": {}}
        section = {"id": "s1", "title": "选择", "question_type": "single_choice",
            "count": 2, "score_each_x100": 100, "item_scores_x100": [100, 100],
            "total_score_x100": 200, "topics": ["Unit 1"]}
        workflow = {"stage": "specification", "draft": {"sections": [section]},
            "confirmed_template": confirmation}
        session = {"session_id": "session-a", "exam_id": "session-a", "version": 3,
            "state": {"workflow": workflow, "structure": {"template_id": "t"}},
            "structure": {"template_id": "t"}, "files": []}
        return confirmation, section, session

    def test_matching_server_derived_fields_are_discarded(self):
        confirmation, section, session = self._derived_field_context()
        repo = MemoryRepository()
        with patch("services.template_search.service.TemplateService.get_current_selection",
                return_value=confirmation), \
                patch("services.workbench.generation_workflow.missing_requirements",
                    return_value=["考试时长"]):
            result = GenerationWorkflowService.advance(repo, session, "message", {
                "changes": {"title": "练习", "total_score_x100": 200,
                    "sections": [dict(section, topics=["模型提供的主题"])]}}, "补充标题")
        self.assertEqual(result[0], "APPLIED")
        self.assertNotIn("total_score_x100", repo.saved[2]["draft"])
        self.assertEqual(repo.saved[2]["draft"]["sections"], [section])

    def test_first_confirmation_discards_model_sections_and_checks_trusted_total(self):
        confirmation, section, session = self._derived_field_context()
        session["state"]["workflow"] = {"stage": "specification", "draft": {}}
        session["structure"] = {"template_id": "t"}
        session["files"] = [{"template_id": "t", "kind": "original"}]
        draft = {"region": {"province": "浙江省", "city": "杭州市"}, "material_id": "book", "subject_label": "英语",
            "grade_label": "九年级", "module": "上册", "purpose": "练习",
            "sections": [section]}
        supplied = {"sections": [dict(section, title="模型改写标题")], "total_score_x100": 200}
        repo = MemoryRepository()
        with patch.object(GenerationWorkflowService, "_confirm_template",
                return_value=(draft, confirmation)), \
                patch("services.workbench.generation_workflow.missing_requirements",
                    return_value=["考试时长"]):
            result = GenerationWorkflowService.advance(repo, session, "message", {
                "changes": {**draft, **supplied}, "confirm_template": True, "authorize_generation": True},
                "确认模板，生成试卷")
        self.assertEqual(result[0], "APPLIED")
        self.assertEqual(repo.saved[2]["draft"]["sections"], [section])
        self.assertEqual(supplied["sections"][0]["title"], "模型改写标题")

    def test_conflicting_derived_total_and_unknown_fields_are_rejected(self):
        confirmation, section, session = self._derived_field_context()
        repo = MemoryRepository()
        with patch("services.template_search.service.TemplateService.get_current_selection",
                return_value=confirmation), self.assertRaisesRegex(ValueError, "总分与当前模板不一致"):
            GenerationWorkflowService.advance(repo, session, "message",
                {"changes": {"total_score_x100": 201}}, "补充规格")
        with self.assertRaisesRegex(ValueError, "规格字段不在工作流允许范围"):
            GenerationWorkflowService.advance(repo, session, "message",
                {"changes": {"invented_field": "value"}}, "补充规格")


if __name__ == "__main__":
    unittest.main()
