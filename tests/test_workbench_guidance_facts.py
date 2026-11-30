"""No fabricated defaults or cross-stage material/region fallback."""
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from services.workbench.guidance_facts import known_facts
from services.workbench.guidance_submission import _resolve_region, _resolve_material, submit_guidance_values
from tests.guidance_explicit_fixture import VALUES
from tests.test_workbench_dynamic_structure_kind import structure


class GuidanceFactsTests(unittest.TestCase):
    def setUp(self):
        self.spec_patch = patch("services.workbench.guidance_submission.SpecService.get_spec", return_value={})
        self.spec_mock = self.spec_patch.start()
        self.addCleanup(self.spec_patch.stop)

    def test_source_grade_and_unknowns(self):
        facts = known_facts({}, None, {'header': {'title': '三年级语文期末卷'}})
        self.assertEqual(facts['grade_label'], '三年级')
        self.assertEqual(facts['subject_label'], '语文')
        for key in ('duration_minutes', 'paper_size', 'region', 'textbook', 'total_score_x100'):
            self.assertNotIn(key, facts)

    def test_confirmed_requirements_override_source(self):
        data = {'state': {'known_values': {'grade_label': '四年级'}, 'draft': {'grade_label': '五年级'}}}
        self.assertEqual(known_facts(data, None, {'header': {'title': '三年级语文'}})['grade_label'], '五年级')

    def test_region_requires_unique_catalog_identity(self):
        for value in ('', '未知县', '新疆', '北京市海淀区'):
            with self.subTest(value=value), self.assertRaises(HTTPException):
                _resolve_region(value)
        self.assertEqual(_resolve_region('北京市北京市')['province_code'], '110000')

    def test_no_other_grade_material_fallback(self):
        with patch('services.workbench.guidance_submission.curriculum_service.repo') as repo:
            repo.get_all_materials.return_value = []
            with self.assertRaises(HTTPException):
                _resolve_material('语文', '三年级', '上册', None)

    def test_empty_submission_cannot_authorize_defaults(self):
        with patch('services.workbench.guidance_submission.WorkbenchRepository') as repo, patch('services.workbench.guidance_submission.GenerationWorkflowService.advance') as advance:
            repo.return_value.get.return_value = {'exam_id': 'isolated', 'version': 1, 'structure': structure(('single_choice',))}
            with self.assertRaises(HTTPException):
                submit_guidance_values('test', 1, {}, True, True, 'key')
            advance.assert_not_called()

    def test_explicit_values_reach_dispatch_without_grade_replacement(self):
        with patch('services.workbench.guidance_submission.WorkbenchRepository') as repo, patch('services.workbench.guidance_submission.GenerationWorkflowService.advance') as advance, patch('services.workbench.guidance_submission._resolve_material', return_value=('primary', '统编版《语文》')), patch('services.curriculum.scope_expander.resolve_curriculum_topics', return_value=['第一单元']):
            repo.return_value.get.return_value = {'exam_id': 'isolated', 'version': 1, 'structure': structure(('single_choice',))}
            submit_guidance_values('test', 1, VALUES, True, True, 'key')
            changes = advance.call_args.args[3]['changes']
            self.assertEqual(changes['grade_label'], '三年级')
            self.assertEqual(changes['stage_year'], 3)
            self.assertEqual(changes['total_score_x100'], 10000)

    def test_invalid_grade_scope_purpose_and_material_are_not_silently_changed(self):
        from services.workbench.guidance_values import grade_coordinates, scope_topics, validate_textbook
        for grade in ('十年级', '未知', ''):
            with self.assertRaises(HTTPException): grade_coordinates(grade)
        self.assertEqual(grade_coordinates('高三'), ('senior', 3))
        for raw in ({'topics': '第一单元'}, {'topics': ['']}, {'topics': [1]}, []):
            with self.assertRaises(HTTPException): scope_topics(raw)
        validate_textbook('统编版《语文》', '小学语文统编版三年级上册')
        with self.assertRaises(HTTPException): validate_textbook('北师大版《语文》', '小学语文统编版三年级上册')

    def test_workflow_confirmed_draft_is_available(self):
        facts = known_facts({'state': {'workflow': {'draft': VALUES}}}, None, {}, {'stage': 'planning'})
        self.assertEqual(facts['grade_label'], '三年级')
        self.assertEqual(facts['taught_scope']['topics'], ['第一单元'])

    def test_current_spec_is_read_for_real_repository_shape(self):
        self.spec_mock.return_value = VALUES
        with patch('services.workbench.guidance_submission.WorkbenchRepository') as repo, patch('services.workbench.guidance_submission.GenerationWorkflowService.advance') as advance, patch('services.workbench.guidance_submission._resolve_material', return_value=('primary', '统编版《语文》')), patch('services.curriculum.scope_expander.resolve_curriculum_topics', return_value=['第一单元']):
            repo.return_value.get.return_value = {'exam_id': 'isolated', 'version': 1, 'state': {'structure': structure(('single_choice',))}}
            submit_guidance_values('test', 1, {}, True, True, 'spec')
            self.spec_mock.assert_called_once_with('isolated')
            changes = advance.call_args.args[3]['changes']
            self.assertEqual(changes['grade_label'], '三年级')
            self.assertEqual(changes['stage'], 'primary')
            self.assertEqual(changes['stage_year'], 3)

    def test_explicit_version_filters_before_selection_and_ambiguity_rejects(self):
        from types import SimpleNamespace
        common = dict(is_visible=True, subject_name='语文', grade_name='三年级', term_name='上册')
        materials = [SimpleNamespace(**common, id='a', title='小学语文统编版三年级上册'), SimpleNamespace(**common, id='b', title='小学语文北师大版三年级上册')]
        with patch('services.workbench.guidance_submission.curriculum_service.repo') as repo:
            repo.get_all_materials.return_value = materials
            self.assertEqual(_resolve_material('语文', '三年级', '上册', None, '北师大版《语文》')[0], 'b')
            with self.assertRaises(HTTPException): _resolve_material('语文', '三年级', '上册', None)
            repo.get_material_by_id.return_value = materials[0]
            with self.assertRaises(HTTPException): _resolve_material('语文', '四年级', '上册', 'a')

    def test_changed_teacher_grade_does_not_reuse_old_spec_material_id(self):
        self.spec_mock.return_value = {**VALUES, 'material_id': 'old-primary'}
        with patch('services.workbench.guidance_submission.WorkbenchRepository') as repo, patch('services.workbench.guidance_submission.GenerationWorkflowService.advance'), patch('services.workbench.guidance_submission._resolve_material', return_value=('new-primary', '统编版《语文》')) as resolve, patch('services.curriculum.scope_expander.resolve_curriculum_topics', return_value=['第一单元']):
            repo.return_value.get.return_value = {'exam_id': 'isolated', 'version': 1, 'state': {'structure': structure(('single_choice',))}}
            submit_guidance_values('test', 1, {'grade_label': '四年级'}, True, True, 'changed')
            self.assertEqual(resolve.call_args.args[1], '四年级')
            self.assertIsNone(resolve.call_args.args[3])

    def test_subject_falls_back_to_original_file_name_not_only_title(self):
        data = {'files': [{'kind': 'original', 'name': '长郡中学2026-2027学年高二上学期开学语文试题_解析版_(1).docx'}]}
        facts = known_facts(data, None, {'header': {'title': '2026年高二暑假作业检测试卷'}})
        self.assertEqual(facts['subject_label'], '语文')
        self.assertEqual(facts['grade_label'], '高二')

    def test_purpose_is_inferred_from_a_plain_paper_title(self):
        facts = known_facts({}, None, {'header': {'title': '2026年高二暑假作业检测试卷'}})
        self.assertEqual(facts['purpose'], 'practice')
        formal = known_facts({}, None, {'header': {'title': '高二语文期末考试卷'}})
        self.assertEqual(formal['purpose'], 'formal')

    def test_short_module_still_resolves_the_full_curriculum_term(self):
        from types import SimpleNamespace
        material = SimpleNamespace(id='m1', title='统编版语文高二选择性必修上册', is_visible=True,
                                   subject_name='语文', grade_name='高二', term_name='选择性必修 上册')
        with patch('services.workbench.guidance_submission.curriculum_service.repo') as repo:
            repo.get_all_materials.return_value = [material]
            self.assertEqual(_resolve_material('语文', '高二', '上册', None)[0], 'm1')
