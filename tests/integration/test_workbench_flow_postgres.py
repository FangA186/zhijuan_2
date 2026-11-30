"""Real PostgreSQL boundaries; model calls are forbidden and fixtures are synthetic."""
import copy
import json
import os
import tempfile
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch

from tests.integration.workbench_flow_fixture import isolated_dsn, fixture, SyntheticPlanner, synthetic_candidate


@unittest.skipUnless(os.getenv('ZHIJUAN_WORKBENCH_FLOW_TEST_DSN'), 'dedicated workbench test DB required')
class WorkbenchFlowPostgresTests(unittest.TestCase):
    def setUp(self):
        isolated_dsn()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch('httpx.Client.request', side_effect=AssertionError('network forbidden')))
        directory = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='zhijuan-flow-test-'))
        self.stack.enter_context(patch('services.template_search.storage.STORE_DIR', Path(directory)))
        from services.workbench.repository import WorkbenchRepository
        self.repository = WorkbenchRepository()
        self.a, self.spec, self.curriculum = fixture(self.repository)
        self.b, _, _ = fixture(self.repository)
        self.stack.enter_context(patch('services.curriculum.search_context.validate_search_context',
                                       return_value=self.curriculum))

    def test_drafts_are_empty_isolated_persistent_and_version_fenced(self):
        from services.api.store import ExamStore, store_for_exam
        from services.exam.spec_service import SpecService
        a_id, b_id = self.a['exam_id'], self.b['exam_id']
        current = store_for_exam('current').get_spec()
        self.assertEqual(store_for_exam(a_id).get_spec(), {})
        self.assertEqual(store_for_exam(b_id).get_spec(), {})
        first = SpecService.update_spec(copy.deepcopy(self.spec), exam_id=a_id, expected_revision=0)
        second = SpecService.update_spec({**self.spec, 'title': '另一个会话'}, exam_id=b_id, expected_revision=0)
        self.assertNotEqual(first['title'], second['title'])
        self.assertEqual(ExamStore(a_id).get_spec()['title'], self.spec['title'])
        with self.assertRaises(ValueError):
            SpecService.update_spec({**self.spec, 'title': '迟到覆盖'}, exam_id=a_id, expected_revision=0)
        self.assertEqual(store_for_exam('current').get_spec(), current)
        self.assertEqual(store_for_exam(b_id).get_spec()['title'], '另一个会话')

    def test_template_selection_uses_exam_identity_not_current(self):
        from services.template_search.repository import TemplateRepository
        from services.exam.spec_service import SpecService
        from uuid import uuid4
        region = self.spec['region']
        before = TemplateRepository().get_current_selection()
        for session in (self.a, self.b):
            SpecService.update_spec(copy.deepcopy(self.spec), exam_id=session['exam_id'], expected_revision=0)
            scope = TemplateRepository()
            scope.create_confirmation({'confirmation_id': str(uuid4()),
                'template_id': session['state']['structure']['template_id'], 'template_version': 1,
                'structure_version': 1, 'target_region': region, 'source_region': None,
                'curriculum': self.curriculum, 'purpose': self.spec['purpose'],
                'corrections_version': 0, 'corrections': {}, 'confirmed_at': '2026-10-12T00:00:00+00:00',
                'acknowledge_region_difference': False, 'source_completeness_acknowledged': True}, exam_id=session['exam_id'])
        a = TemplateRepository().get_current_selection(self.a['exam_id'])
        b = TemplateRepository().get_current_selection(self.b['exam_id'])
        self.assertEqual(a['template_id'], self.a['state']['structure']['template_id'])
        self.assertEqual(b['template_id'], self.b['state']['structure']['template_id'])
        self.assertNotEqual(a['confirmation_id'], b['confirmation_id'])
        self.assertEqual(TemplateRepository().get_current_selection(), before)

    def test_confirm_plan_generate_render_and_repeat_without_new_model_admission(self):
        from services.api.repositories import PostgresJobRepository
        from services.api.store import store_for_exam
        from services.exam.job_service import GenerationJobService
        from services.template_search.service import TemplateService
        from services.workbench.generation_workflow import GenerationWorkflowService
        from services.workbench.generation_reconcile import reconcile_workbench_generation
        from services.worker.planning import run_planning
        from services.worker.jobs import run_job
        jobs = PostgresJobRepository()
        self.stack.enter_context(patch.object(GenerationJobService, 'runtime_readiness', return_value={'ready': True}))
        changes = {key: value for key, value in self.spec.items() if key not in {
            'confirmed_template', 'sections', 'total_score_x100', 'multiple_choice_partial_score_x100'}}
        result = GenerationWorkflowService.advance(self.repository, self.a, 'synthetic-flow-command',
            {'changes': changes, 'confirm_template': True, 'authorize_generation': True},
            '确认本次范围已学，确认采用当前模板，原卷完整，按上述规格生成试卷。')
        self.assertEqual(result[0], 'PENDING', result[1])
        admitted = self.repository.get(self.a['session_id'])
        workflow = admitted['state']['workflow']
        self.assertEqual(workflow['stage'], 'planning')
        planner = SyntheticPlanner()
        run_planning(workflow['plan_id'], adapter=planner)
        run_planning(workflow['plan_id'], adapter=planner)
        self.assertEqual(planner.calls, 1)
        reconcile_workbench_generation(repository=self.repository)
        generating = self.repository.get(self.a['session_id'])['state']['workflow']
        self.assertEqual(generating['stage'], 'generating', generating)
        generation_id = generating['generation_job_id']
        before = len(jobs.pending_dispatches())
        reconcile_workbench_generation(repository=self.repository)
        self.assertEqual(len(jobs.pending_dispatches()), before)
        run_job(generation_id, repository=jobs, generate=synthetic_candidate)
        self.assertEqual(jobs.get_by_job_id(generation_id)['status'], 'COMPLETED')
        reconcile_workbench_generation(repository=self.repository)
        done = self.repository.get(self.a['session_id'])
        self.assertEqual(done['state']['workflow']['stage'], 'completed', done['state']['workflow'])
        generated = [f for f in done['files'] if f['kind'] == 'generated']
        self.assertEqual(len(generated), 2)
        for file in generated:
            self.assertEqual((file['session_id'], file['exam_id'], file['job_id']),
                             (self.a['session_id'], self.a['exam_id'], generation_id))
            _, data = TemplateService.read_asset(file['template_id'], file['id'])
            if file['media_type'] == 'application/pdf':
                self.assertTrue(data.startswith(b'%PDF-'))
            else:
                with zipfile.ZipFile(BytesIO(data)) as archive:
                    xml = archive.read('word/document.xml').decode()
                self.assertIn('合成验收题', xml)
                self.assertNotIn('PRIVATE_ANSWER_SENTINEL', xml)
        reconcile_workbench_generation(repository=self.repository)
        self.assertEqual(self.repository.get(self.a['session_id'])['files'], done['files'])
        self.assertEqual(store_for_exam(self.b['exam_id']).get_spec(), {})
        self.assertEqual(self.repository.get(self.b['session_id'])['version'], self.b['version'])
        # A legacy terminal record must not turn a later negative message into another paid job.
        stale_state = copy.deepcopy(done['state'])
        stale_state['workflow']['authorization'] = 'stale-consumed-authorization'
        with self.repository.psycopg.connect(self.repository.dsn) as connection:
            connection.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                               (json.dumps(stale_state), self.a['session_id']))
        with patch('services.exam.planning_service.PlanningService.start',
                   side_effect=AssertionError('unexpected paid planning admission')):
            no_generation = GenerationWorkflowService.advance(self.repository,
                self.repository.get(self.a['session_id']), 'negative-after-completion',
                {'authorize_generation': False}, '不要生成试卷，先解释规格。')
        self.assertEqual(no_generation[0], 'APPLIED')
        self.assertEqual(len(jobs.pending_dispatches()), before)

    def test_old_saved_template_is_adopted_from_raw_structure_without_reparse(self):
        from services.template_search.repository import TemplateRepository
        from services.workbench.generation_workflow import GenerationWorkflowService
        from services.exam.job_service import GenerationJobService
        from services.api.store import store_for_exam
        raw = copy.deepcopy(self.a['state']['structure'])
        raw['header'].update(title='', duration_minutes=None, student_fields=[])
        raw['layout'] = {'paper_size': None, 'columns': None, 'font_size_pt': None}
        fields = ['header.title', 'header.duration_minutes', 'header.student_fields', 'header.source_region',
                  'layout.paper_size', 'layout.columns', 'layout.font_size_pt',
                  'sections[*].questions[*].answer_space.lines', 'sections[*].questions[*].answer_space.height_mm']
        raw['unresolved'] = [{'field': key, 'reason': 'Synthetic source unknown'} for key in fields]
        raw['sections'][0]['title'] = '听力测试'
        raw['sections'][0]['questions'][0]['kind'] = 'listening_image_selection'
        raw['sections'][0]['questions'][1]['kind'] = 'listening_multiple_choice'
        templates = TemplateRepository()
        saved = templates.get_template(raw['template_id'])
        saved['template_version'] += 1
        saved['structure'].pop('total_score_source', None)
        slots = saved['structure']['sections'][0]['slots']
        for slot, question in zip(slots, raw['sections'][0]['questions']):
            slot['question_type'] = question['kind']; slot.pop('source_kind', None)
        saved['review_items'] = [{'code': 'STRUCTURE_UNRESOLVED', 'blocking': True, 'message': key} for key in fields]
        templates.save_version(raw['template_id'], saved)
        with self.repository.psycopg.connect(self.repository.dsn) as connection:
            connection.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                               (json.dumps({'structure': raw}), self.a['session_id']))
        changes = {k: v for k, v in self.spec.items() if k not in {
            'confirmed_template', 'sections', 'total_score_x100', 'multiple_choice_partial_score_x100'}}
        self.stack.enter_context(patch.object(GenerationJobService, 'runtime_readiness', return_value={'ready': True}))
        result = GenerationWorkflowService.advance(self.repository, self.repository.get(self.a['session_id']),
            'legacy-template-command', {'changes': changes, 'confirm_template': True, 'authorize_generation': True},
            '确认本次已学范围，确认模板，原卷完整；听力图片选择题改为同分值文字选择题，生成试卷，不生成音频。')
        self.assertEqual(result[0], 'PENDING', result[1])
        adopted = templates.get_template(raw['template_id'])
        self.assertEqual(adopted['structure']['total_score_source'], 'structure')
        self.assertEqual([x['question_type'] for x in adopted['structure']['sections'][0]['slots']],
                         ['single_choice', 'single_choice'])
        original = self.repository.get(self.a['session_id'])['state']['structure']
        self.assertEqual(original, raw)
        self.assertEqual(store_for_exam(self.b['exam_id']).get_spec(), {})


if __name__ == '__main__':
    unittest.main()
