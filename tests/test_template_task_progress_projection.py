"""Task progress is bound to the stored job and never fabricates execution."""
import unittest
from services.workbench.structure_feedback import project_template_task


class TemplateTaskProgressTests(unittest.TestCase):
    def job(self, **changes):
        return {'job_id': 'job', 'job_kind': 'template_parse', 'status': 'QUEUED',
            'stage': 'queued', 'version': 1, 'workbench_message_id': 'message-1',
            'created_at': '2026-10-21T09:38:42+00:00', 'started_at': None,
            'updated_at': '2026-10-21T09:38:42+00:00', **changes}

    def test_queued_reports_real_admission_time_without_start_or_percent(self):
        task = project_template_task(self.job(), 'job')
        self.assertEqual(task['kind'], 'template_parse')
        self.assertEqual(task['message_id'], 'message-1')
        self.assertEqual(task['status'], 'QUEUED')
        self.assertEqual(task['created_at'], '2026-10-21T09:38:42+00:00')
        self.assertIsNone(task['started_at'])
        self.assertIsNone(task['progress'])
        self.assertIsNone(task['run_id'])

    def test_unknown_states_are_reconciliation_never_retryable_failure(self):
        for status in ['UNKNOWN', 'TIMED_OUT', 'unexpected', None]:
            task = project_template_task(self.job(status=status, stage='failed'), 'job')
            self.assertEqual(task['status'], 'RECONCILING')
            self.assertEqual(task['stage'], 'reconciling')
        self.assertEqual(project_template_task(self.job(status='FAILED'), 'job')['status'], 'FAILED')

    def test_public_fields_filter_bad_ids_timestamps_and_private_content(self):
        job = self.job(workbench_message_id='private\nbody', created_at='not-a-time',
            started_at='2026-10-21T10:00:00Z', deadline_utc='2026-10-21T11:00:00Z',
            output='PRIVATE', usage={'private': 'PRIVATE'}, feedback={
                'source_pages': 6, 'received_chars': 120, 'raw_output': 'PRIVATE',
                'last_output_at': '2026-10-21T10:01:00Z'})
        task = project_template_task(job, 'job')
        self.assertIsNone(task['message_id'])
        self.assertIsNone(task['created_at'])
        self.assertEqual(task['started_at'], '2026-10-21T10:00:00+00:00')
        self.assertEqual(task['deadline_utc'], '2026-10-21T11:00:00+00:00')
        self.assertEqual(task['feedback']['source_pages'], 6)
        self.assertEqual(task['feedback']['received_chars'], 120)
        self.assertNotIn('PRIVATE', str(task))

    def test_upload_message_binding_preserves_prefix_and_rejects_other_text(self):
        message_id = 'upload:5b338db0-49b9-5ebe-8b4a-0b04faaca557'
        self.assertEqual(project_template_task(self.job(workbench_message_id=message_id), 'job')['message_id'], message_id)
        for invalid in ['other:message', 'upload:private body', 'upload:' + 'a' * 101]:
            self.assertIsNone(project_template_task(self.job(workbench_message_id=invalid), 'job')['message_id'])

    def test_wrong_task_or_kind_never_projects_other_job(self):
        self.assertIsNone(project_template_task(self.job(), 'other'))
        self.assertIsNone(project_template_task(self.job(job_kind='planning'), 'job'))

    def test_terminal_upstream_stream_failure_has_actionable_message(self):
        task = project_template_task(self.job(status='FAILED', stage='failed',
            error_code='HERMES_RECONCILED_TERMINAL'), 'job')
        self.assertEqual(task['status'], 'FAILED')
        self.assertIn('上游解析调用已终止', task['error'])
        self.assertIn('重新解析', task['error'])
