"""Real isolated PostgreSQL/outbox; fake planner and no model/network access."""
import copy
import json
from uuid import uuid4
from unittest.mock import patch
from reference_code.adapter_contract import RunResult
from tests.integration.test_workbench_flow_postgres import WorkbenchFlowPostgresTests
from tests.integration.workbench_flow_fixture import SyntheticPlanner


class CompletionRuntime:
    def __init__(self, unknown=False, bad=False):
        self.calls, self.reads, self.unknown, self.bad = 0, 0, unknown, bad

    def output(self):
        return RunResult('SUCCEEDED', {'summary': '依据教师要求补齐未知题型与分值，已知结构不变。',
            'conflicts': [], 'slots': [], 'template_completion': [
                {'question_id': 'q1', 'kind': 'single_choice', 'score_x100': 100},
                {'question_id': 'q2', 'kind': 'single_choice', 'score_x100': 101 if self.bad else 100}]}, (), {}, None)

    def run(self, job, session, text, emit, cancelled):
        assert not cancelled()
        self.calls += 1
        emit({'event': 'hermes_run_admitted', 'run_id': 'run_synthetic_completion'})
        if self.unknown: return RunResult('UNKNOWN', None, (), {}, 'HERMES_STATUS_UNKNOWN')
        emit({'event': 'hermes_run_completed', 'output_valid': True, 'usage': {}})
        return self.output()

    def reconcile(self, *args):
        self.reads += 1
        return self.output()


class TemplateCompletionPostgresTests(WorkbenchFlowPostgresTests):
    def prepare_completion(self):
        from services.workbench.template_completion import queue_completion
        from services.exam.job_service import GenerationJobService
        self.stack.enter_context(patch.object(GenerationJobService, 'runtime_readiness', return_value={'ready': True}))
        self.stack.enter_context(patch('services.workbench.blank_template.store_blank_files', return_value=[
            {'asset_id': str(uuid4()), 'filename': '空白模板.pdf', 'media_type': 'application/pdf'}]))
        raw = copy.deepcopy(self.a['state']['structure'])
        raw['sections'][0]['questions'][0]['kind'] = None
        raw['sections'][0]['questions'][1]['score_x100'] = None
        with self.repository.psycopg.connect(self.repository.dsn) as conn:
            conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                         (json.dumps({'structure': raw}), self.a['session_id']))
        session = self.repository.get(self.a['session_id'])
        self.command_id = 'confirm-' + uuid4().hex
        changes = {k: v for k, v in self.spec.items() if k not in
                   {'confirmed_template', 'sections', 'total_score_x100', 'multiple_choice_partial_score_x100'}}
        args = {'changes': changes, 'confirm_template': True, 'authorize_generation': True}
        snapshot = queue_completion(self.repository, session, self.command_id, args,
                                    '确认本次已学范围，确认采用模板，页数完整，开始生成试卷。')
        return session, args, snapshot['state']['task']['id']

    def test_completion_then_original_planner_and_generation_without_guessing(self):
        from services.workbench.template_completion import queue_completion
        from services.workbench.command_worker import run_workbench_message
        from services.api.repositories import PostgresJobRepository
        from services.api.store import store_for_exam
        from services.worker.planning import run_planning
        from services.workbench.generation_reconcile import reconcile_workbench_generation
        session, args, job_id = self.prepare_completion()
        other_before = self.repository.get(self.b['session_id'])
        replay = queue_completion(self.repository, session, self.command_id, args,
                                 '确认本次已学范围，确认采用模板，页数完整，开始生成试卷。')
        self.assertEqual(replay['state']['task']['id'], job_id)
        runtime = CompletionRuntime()
        run_workbench_message(job_id, repository=PostgresJobRepository(), runtime=runtime)
        run_workbench_message(job_id, repository=PostgresJobRepository(), runtime=runtime)
        self.assertEqual(runtime.calls, 1)
        current = self.repository.get(session['session_id'])
        self.assertEqual(current['state']['structure']['sections'][0]['questions'][1]['score_x100'], 100)
        self.assertEqual(current['state']['workflow']['stage'], 'planning')
        planner = SyntheticPlanner()
        run_planning(current['state']['workflow']['plan_id'], adapter=planner)
        self.assertEqual(planner.calls, 1)
        reconcile_workbench_generation(repository=self.repository)
        current = self.repository.get(session['session_id'])
        self.assertEqual(current['state']['workflow']['stage'], 'generating')
        self.assertEqual(self.repository.get(self.b['session_id']), other_before)
        self.assertEqual(store_for_exam(session['exam_id']).get_blueprint()['total_score_x100'], 200)

    def test_unknown_only_reconciles_existing_run(self):
        from services.workbench.command_worker import run_workbench_message, reconcile_workbench_message
        from services.api.repositories import PostgresJobRepository
        _, _, job_id = self.prepare_completion()
        jobs = PostgresJobRepository(); runtime = CompletionRuntime(unknown=True)
        run_workbench_message(job_id, repository=jobs, runtime=runtime)
        self.assertEqual(jobs.get_by_job_id(job_id)['status'], 'RECONCILING')
        run_workbench_message(job_id, repository=jobs, runtime=runtime)
        reconcile_workbench_message(job_id, repository=jobs, runtime=runtime)
        self.assertEqual((runtime.calls, runtime.reads), (1, 1))
        self.assertEqual(jobs.get_by_job_id(job_id)['status'], 'COMPLETED')

    def test_invalid_completion_never_enters_normal_planning(self):
        from services.workbench.command_worker import run_workbench_message
        from services.api.repositories import PostgresJobRepository
        _, _, job_id = self.prepare_completion()
        before = self.repository.get(self.a['session_id'])['state']['structure']
        run_workbench_message(job_id, repository=PostgresJobRepository(), runtime=CompletionRuntime(bad=True))
        after = self.repository.get(self.a['session_id'])
        self.assertEqual(after['state']['structure'], before)
        self.assertFalse((after['state'].get('workflow') or {}).get('plan_id'))
        self.assertEqual(PostgresJobRepository().get_by_job_id(job_id)['status'], 'FAILED')

    def test_late_completion_does_not_overwrite_changed_structure(self):
        from services.workbench.command_worker import run_workbench_message
        from services.api.repositories import PostgresJobRepository
        _, _, job_id = self.prepare_completion()
        current = self.repository.get(self.a['session_id']); state = current['state']
        state['structure']['version'] += 1
        with self.repository.psycopg.connect(self.repository.dsn) as conn:
            conn.execute('UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb WHERE session_id=%s',
                         (json.dumps(state), self.a['session_id']))
        runtime = CompletionRuntime()
        run_workbench_message(job_id, repository=PostgresJobRepository(), runtime=runtime)
        self.assertEqual(runtime.calls, 0)
        self.assertEqual(self.repository.get(self.a['session_id'])['state']['structure']['version'], 2)

    def test_changed_spec_during_completion_does_not_start_planning(self):
        from services.workbench.command_worker import run_workbench_message
        from services.api.repositories import PostgresJobRepository
        from services.api.store import store_for_exam
        _, _, job_id = self.prepare_completion()
        runtime = CompletionRuntime()
        original = runtime.run
        def change_spec(*args):
            result = original(*args)
            state = store_for_exam(self.a['exam_id'])
            state.update_spec(self.spec, expected_revision=state.get_spec_revision())
            return result
        runtime.run = change_spec
        run_workbench_message(job_id, repository=PostgresJobRepository(), runtime=runtime)
        current = self.repository.get(self.a['session_id'])
        self.assertIsNone(current['state']['structure']['sections'][0]['questions'][0]['kind'])
        self.assertNotIn('plan_id', current['state']['workflow'])
