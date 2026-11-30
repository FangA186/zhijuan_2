"""Offline regression: uncertain reference metadata cannot authorize generation."""
import copy
import unittest
from unittest.mock import patch

from services.workbench.guidance import derive_session_guidance
from services.workbench.template_binding import project_structure
from tests.test_workbench_dynamic_structure_kind import structure
from tests.guidance_explicit_fixture import VALUES


class GuidanceBlockersTests(unittest.TestCase):
    def setUp(self):
        self.spec_patch = patch("services.workbench.guidance_submission.SpecService.get_spec", return_value={})
        self.spec_mock = self.spec_patch.start()
        self.addCleanup(self.spec_patch.stop)

    def test_confirmation_queues_ai_completion_before_strict_planning(self):
        from services.workbench.guidance_submission import submit_guidance_values
        session = {"session_id": "test", "exam_id": "isolated", "version": 1,
                   "structure": structure((None,))}
        with patch("services.workbench.guidance_submission.WorkbenchRepository") as repo, \
                patch("services.workbench.guidance_submission.GenerationWorkflowService.advance") as advance, \
                patch("services.workbench.guidance_submission._resolve_material", return_value=("fake", "统编版《语文》")), \
                patch("services.curriculum.scope_expander.resolve_curriculum_topics", return_value=["单元"]):
            repo.return_value.get.return_value = session
            submit_guidance_values("test", 1, VALUES, True, True, "test-key")
            advance.assert_not_called()
            repo.return_value.admit_message.assert_called_once()
            self.assertIn('template_completion', repo.return_value.admit_message.call_args.kwargs)

    def test_missing_child_scores_are_not_invented_or_written_into_source(self):
        raw = structure(("short_answer",))
        parent = raw["sections"][0]["questions"][0]
        parent["children"] = [dict(copy.deepcopy(parent), id=f"child-{i}", score_x100=None)
                              for i in range(2)]
        before = copy.deepcopy(raw)
        projected, issues = project_structure(raw)
        self.assertEqual(raw, before)
        self.assertEqual([s["score_x100"] for s in projected["sections"][0]["slots"]], [None, None])
        self.assertTrue(any(i["blocking"] for i in issues))

    def test_section_total_does_not_imply_equal_item_scores(self):
        raw = structure(("single_choice", "single_choice"))
        for question in raw["sections"][0]["questions"]:
            question["score_x100"] = None
        projected, issues = project_structure(raw)
        self.assertEqual(projected["sections"][0]["item_scores_x100"], [])
        self.assertTrue(any(i["code"] == "SECTION_SCORES_UNKNOWN" and i["blocking"] for i in issues))

    def test_inferred_score_and_kind_remain_blocking_but_layout_does_not(self):
        raw = structure(("short_answer",))
        raw["unresolved"] = [{"field": f, "reason": "待核对"} for f in
                             ("q-1.score_x100", "q-1.kind", "layout.paper_size", "q-1.answer_space")]
        _, issues = project_structure(raw)
        self.assertEqual([i["blocking"] for i in issues], [True, True, False, False])
        guidance = derive_session_guidance({"state": {"structure": raw}}, None, None, None)
        self.assertEqual(len(guidance["blocking_reasons"]), 2)
        self.assertEqual(guidance["status_label"], "待补充要求")

    def test_unmapped_kind_blocks_even_without_unresolved_entry(self):
        raw = structure((None,))
        guidance = derive_session_guidance({"state": {"structure": raw}}, None, None, None)
        self.assertTrue(guidance["blocking_reasons"])

    def test_layout_only_does_not_block_and_derivation_does_not_mutate(self):
        raw = structure(("single_choice",))
        raw["unresolved"] = [{"field": "layout.paper_size", "reason": "未给出"}]
        data = {"state": {"structure": raw}}
        before = copy.deepcopy(data)
        guidance = derive_session_guidance(data, None, None, None)
        self.assertEqual(guidance["blocking_reasons"], [])
        self.assertEqual(data, before)

    def test_complete_structure_keeps_original_one_step_admission(self):
        from services.workbench.guidance_submission import submit_guidance_values
        session = {'session_id': 'test', 'exam_id': 'isolated', 'version': 1,
                   'structure': structure(('single_choice',))}
        with patch('services.workbench.guidance_submission.WorkbenchRepository') as repo, \
                patch('services.workbench.guidance_submission.GenerationWorkflowService.advance') as advance, \
                patch('services.workbench.guidance_submission._resolve_material', return_value=('fake', '统编版《语文》')), \
                patch('services.curriculum.scope_expander.resolve_curriculum_topics', return_value=['单元']):
            repo.return_value.get.return_value = session
            submit_guidance_values('test', 1, VALUES, True, True, 'test-key')
            advance.assert_called_once()
            repo.return_value.admit_message.assert_not_called()
