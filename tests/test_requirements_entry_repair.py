"""Regressions from the real new-session requirements failure."""
import copy
from unittest import TestCase
from unittest.mock import patch, Mock
from reference_code.adapter_contract import RunResult
from services.requirements.validation import apply_adjustments, SourceStructureReview
from services.workbench.template_binding import project_structure
from services.exam.template_structure import safe_template_structure
from services.api.routes import workbench_routes
from tests.requirements_fixture import fixture
from tests.test_requirements_worker import RequirementsWorkerTests


class RequirementsEntryRepair(TestCase):
    def test_fill_in_blank_is_normalized_at_section_and_slot_boundaries(self):
        raw = fixture()[2]
        for section in raw['sections']:
            for question in section['questions']:
                question['kind'] = 'fill_in_blank'
        projected, issues = project_structure(raw)
        self.assertFalse(any(i['code'] == 'STRUCTURE_KIND_UNMAPPED' for i in issues))
        self.assertTrue(all(s['question_type'] == 'fill_blank' for s in projected['sections']))
        safe_template_structure(projected)
        for section in projected['sections']:
            section['question_type'] = 'fill_in_blank'
        safe_template_structure(projected)

    def test_ambiguous_mixed_kind_is_not_silently_reclassified(self):
        raw = fixture()[2]
        raw['sections'][0]['questions'][0]['kind'] = 'mixed'
        with self.assertRaisesRegex(SourceStructureReview, '未确定或尚未支持'):
            apply_adjustments(raw, [], 200)

    def test_alternating_errors_stop_after_three_repairs(self):
        values = []
        for index in range(4):
            p = copy.deepcopy(fixture()[3]); p['summary'] = str(index)
            values.append(RunResult('SUCCEEDED', p if index == 0 else {
                'requirements_proposal': p, 'business_changes': False}, (), {}, None))
        with patch('services.requirements.worker.validate_proposal',
                   side_effect=[ValueError('field-a'), ValueError('field-b'), ValueError('field-a'), ValueError('field-b')]):
            job, runtime, _ = RequirementsWorkerTests().run_worker(values)
        self.assertEqual(job['status'], 'PAUSED')
        self.assertEqual(runtime.run.call_count, 4)
        self.assertIn('自动修正已停止', job['error'])

    def test_source_review_stops_without_model_repair(self):
        with patch('services.requirements.worker.validate_proposal', side_effect=SourceStructureReview('原题型待核对')):
            job, runtime, _ = RequirementsWorkerTests().run_worker([RunResult('SUCCEEDED', fixture()[3], (), {}, None)])
        self.assertEqual((job['status'], runtime.run.call_count), ('PAUSED', 1))

    def test_new_ui_session_requests_draft_first_by_default(self):
        repo = Mock(); repo.create.return_value = 'new-session'
        with patch.object(workbench_routes, 'WorkbenchRepository', return_value=repo), \
                patch.object(workbench_routes, '_snapshot', return_value={'session_id': 'new-session'}):
            workbench_routes.create_session('new-ui-key')
        repo.create.assert_called_once_with('new-ui-key', draft_first=True)
