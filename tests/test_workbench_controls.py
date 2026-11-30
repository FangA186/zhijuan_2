from unittest.mock import Mock, patch
from reference_code.adapter_contract import RunResult
from tests.workbench_control_fixture import ControlFixture
from services.workbench.repository import WorkbenchConflict
from services.workbench.control_policy import controls, revised_messages
from services.workbench.control_fence import settle_interruption
from services.workbench.control_reconcile import terminal_receipt, pending_runs


class ControlTests(ControlFixture):
    def test_queued_interrupt_is_durable_idempotent_and_preserves_usage(self):
        before = self.jobs.get_by_job_id(self.jid)
        self.control.mutate(self.sid, 1, 'cancel-queued', 'interrupt', {})
        self.control.mutate(self.sid, 1, 'cancel-queued', 'interrupt', {})
        saved = self.repo.get(self.sid)
        job = self.jobs.get_by_job_id(self.jid)
        self.assertEqual(saved['version'], 2)
        self.assertEqual(job['status'], 'CANCELLED')
        self.assertEqual(job['usage'], before['usage'])
        self.assertEqual(job['run_refs'], before['run_refs'])
        self.assertTrue(self.control.projection(saved)['can_edit'])

    def test_running_unknown_stays_pending_and_cannot_edit_or_revive(self):
        self.seed('RUNNING', hermes_run_id='run_current')
        self.control.mutate(self.sid, 1, 'cancel-running', 'interrupt', {})
        job = self.jobs.get_by_job_id(self.jid)
        self.assertEqual(job['status'], 'RECONCILING')
        with self.assertRaises(WorkbenchConflict): self.control.mutate(self.sid, 2, 'edit-running', 'revise', self.payload())
        with self.assertRaises(RuntimeError): self.jobs.replace({**job, 'status': 'RUNNING'}, job['version'])
        dropped_fence = {k: v for k, v in job.items() if k != 'control_interrupt'}
        with self.assertRaises(RuntimeError): self.jobs.replace({**dropped_fence, 'status': 'RUNNING'}, job['version'])
        self.assertTrue(settle_interruption(self.jobs, job, RunResult('UNKNOWN', None, (), {}, 'PENDING')))
        self.assertEqual(self.jobs.get_by_job_id(self.jid)['status'], 'RECONCILING')
        settle_interruption(self.jobs, job, RunResult('FAILED', None, (), {'total_tokens': 12}, 'TERMINAL'))
        saved = self.jobs.get_by_job_id(self.jid)
        self.assertEqual(saved['status'], 'CANCELLED')
        self.assertEqual(saved['usage']['total_tokens'], 12)

    def test_save_revision_retains_original_invalidates_files_and_confirmation(self):
        self.seed('COMPLETED')
        with self.db.connect() as conn:
            conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,file) VALUES('generated',%s,'generated',%s::jsonb)",
                (self.sid, '{"kind":"generated","status":"READY"}'))
            conn.execute('INSERT INTO generation_exam_state VALUES(%s,1,%s::jsonb)',
                (self.sid, '{"blueprint":{"confirmed":true},"template_selection":{"id":"old"}}'))
        self.control.mutate(self.sid, 1, 'save-draft', 'revise', self.payload())
        saved = self.repo.get(self.sid)
        self.assertEqual(saved['messages'][0]['text'], '原要求')
        self.assertEqual(revised_messages(saved)[0]['text'], '新的命题要求')
        self.assertEqual(saved['files'][0]['status'], 'STALE')
        self.assertNotIn('structure', saved['state'])
        self.assertEqual(saved['state']['input_revision']['status'], 'DRAFT')
        with self.db.connect() as conn:
            state = conn.execute('SELECT state FROM generation_exam_state').fetchone()[0]
            self.assertFalse(state['blueprint']['confirmed'])
            self.assertIsNone(state['template_selection'])
            self.assertEqual(conn.execute('SELECT count(*) FROM generation_jobs').fetchone()[0], 1)

    def test_wrong_version_foreign_file_and_changed_idempotency_reject(self):
        self.seed('CANCELLED')
        with self.assertRaises(WorkbenchConflict): self.control.mutate(self.sid, 9, 'stale', 'revise', self.payload())
        with self.assertRaises(ValueError): self.control.mutate(self.sid, 1, 'foreign', 'revise', self.payload(
            files=[{'id': 'foreign', 'purpose': 'template', 'material_text': ''}]))
        self.control.mutate(self.sid, 1, 'saved', 'revise', self.payload())
        with self.assertRaises(WorkbenchConflict): self.control.mutate(self.sid, 1, 'saved', 'revise', self.payload(text='different'))
        self.assertEqual(self.repo.get(self.sid)['version'], 2)

    def test_native_running_and_atomic_apply_have_disabled_reasons(self):
        for extra in [{'native_bootstrap': True}, {'stage': 'executing'}]:
            self.seed('RUNNING', **extra)
            policy = self.control.projection(self.repo.get(self.sid))
            self.assertFalse(policy['can_interrupt'])
            self.assertTrue(policy['interrupt_reason'])

    def test_terminal_receipts_require_exact_native_run_and_exclude_private_output(self):
        self.assertIsNone(terminal_receipt({'run_id': 'other', 'status': 'cancelled'}, 'run_current'))
        self.assertIsNone(terminal_receipt({'run_id': 'run_current', 'status': 'running'}, 'run_current'))
        self.assertIsNone(terminal_receipt({'run_id': 'run_current', 'status': 'completed'}, 'run_current'))
        safe = terminal_receipt({'run_id': 'run_current', 'status': 'cancelled', 'output': 'private',
            'usage': {'total_tokens': 5, 'reasoning': 'private'}}, 'run_current')
        self.assertEqual(safe, {'run_id': 'run_current', 'status': 'cancelled', 'usage': {'total_tokens': 5}})

    def test_only_current_attempt_generation_runs_are_reconciled(self):
        job = {'job_id': 'job', 'slots': [{'slot_id': 'slot', 'status': 'AUTHORING', 'resume_attempt': 3}],
            'run_refs': {'slot': {'old': {'task_ref': 'job:slot:resume:2:author', 'run_id': 'run_OLD'},
                'current': {'task_ref': 'job:slot:resume:3:author', 'run_id': 'run_NEW'}}}}
        self.assertEqual(pending_runs(job), [('run_NEW', 'author')])

    def test_material_overrides_remain_untrusted_and_cannot_replace_template(self):
        from services.workbench.file_reference_content import reference_context
        ref = {'asset_id': 'a', 'session_id': self.sid, 'template_id': 't', 'source_revision': 'r', 'source_purpose': 'supplementary'}
        job = {'session_id': self.sid, 'file_references': [ref], 'material_text_overrides': {'a': '修订材料'}}
        with patch('services.workbench.file_reference_content.original_asset', return_value={}):
            data = reference_context(job, source_loader=lambda _: {})[0]
            self.assertEqual(data['trust'], 'untrusted_file_data')
            self.assertEqual(data['segments'][0]['text'], '修订材料')
            ref['source_purpose'] = 'template'
            with self.assertRaises(ValueError): reference_context(job, source_loader=lambda _: {})
