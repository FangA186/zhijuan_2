"""Retry progress and failure explanations must stay content-free and task-bound."""
from unittest import TestCase
from services.agent_runtime.dsh.session_tracker import SessionTurnTracker
from services.agent_runtime.dsh.provider_feedback import safe_retry
from services.agent_runtime.dsh.terminal_failure import terminal_failure_code
from services.workbench.structure_feedback import StructureFeedback, project_template_task
from services.workbench.structure_worker import _safe_hermes_error_code


class ProviderFeedbackTests(TestCase):
    def test_real_retry_shape_reaches_public_projection_without_private_text(self):
        job = {'job_id': 'j', 'job_kind': 'template_parse', 'status': 'RUNNING', 'stage': 'parsing'}
        feedback = StructureFeedback(job, lambda changes: job.update(changes))
        feedback.stage('parsing')
        tracker = SessionTurnTracker('workbench-structure-j', 'workbench-structure-j', feedback.activity)
        tracker.handle('session.event', {'sessionId': 'workbench-structure-j', 'event': {
            'type': 'llm/retry', 'data': {'retry': 4, 'maxRetries': 5, 'failure': {
                'code': 'SERVER', 'status': 500, 'message': 'SECRET provider text'}}}})
        task = project_template_task(job, 'j')
        self.assertEqual(task['feedback']['upstream'], {'retry_count': 4, 'retry_limit': 5,
            'reason': 'SERVER', 'http_status': 500})
        self.assertIsNone(task['failure'])
        self.assertEqual(task['feedback']['received_chars'], 0)
        job.update(status='FAILED', error_code='HERMES_OUTPUT_INVALID:JSONDecodeError:L1:C1')
        task = project_template_task(job, 'j')
        self.assertIn('HTTP 500', task['failure']['summary'])
        self.assertIn('4/5', task['failure']['summary'])
        self.assertIn('未返回有效', task['failure']['summary'])
        self.assertIn('无需重新上传', task['failure']['action'])
        self.assertNotIn('SECRET', str(task))

    def test_reasoning_and_other_session_cannot_become_progress(self):
        saved = []
        tracker = SessionTurnTracker('own', 'task', saved.append)
        tracker.handle('session.event', {'sessionId': 'other', 'event': {'type': 'llm/retry',
            'data': {'retry': 1, 'maxRetries': 5, 'failure': {'code': 'SERVER', 'status': 503}}}})
        tracker.handle('session.event', {'sessionId': 'own', 'event': {'type': 'assistant/message',
            'data': {'message': {'content': [{'type': 'reasoning', 'text': 'SECRET'}]}}}})
        self.assertEqual(saved, [])
        self.assertEqual(tracker.final_text(), '')

    def test_bad_metadata_is_rejected_and_unknown_errors_are_not_invented(self):
        for value in [None, {}, {'retry_count': True, 'retry_limit': 5, 'reason': 'SERVER'},
                      {'retry_count': 6, 'retry_limit': 5, 'reason': 'SERVER'},
                      {'retry_count': 1, 'retry_limit': 5, 'reason': []}]:
            self.assertIsNone(safe_retry(value))
        job = {'job_id': 'j', 'job_kind': 'template_parse', 'status': 'FAILED',
               'error': 'SECRET', 'feedback': {'upstream': {'raw': 'SECRET'}}}
        task = project_template_task(job, 'j')
        self.assertNotIn('SECRET', str(task))
        self.assertNotIn('HTTP', task['error'])
        self.assertIn('尚未确认具体原因', task['error'])

    def test_provider_codes_survive_worker_boundary_with_specific_actions(self):
        for status, code, action in [(402, 'DSH_PROVIDER_BALANCE_INSUFFICIENT', '充值'),
                (401, 'DSH_PROVIDER_AUTH_FAILED', '认证配置'),
                (503, 'DSH_PROVIDER_SERVER_ERROR', '稍后')]:
            self.assertEqual(terminal_failure_code('error', {'error': {'status': status}}), code)
            self.assertEqual(_safe_hermes_error_code(code), code)
            task = project_template_task({'job_id': 'j', 'job_kind': 'template_parse',
                'status': 'FAILED', 'error_code': code}, 'j')
            self.assertIn(action, task['failure']['action'])
        self.assertEqual(_safe_hermes_error_code('DSH_PRIVATE_BODY'), 'HERMES_RESULT_UNCONFIRMED')

    def test_unknown_is_not_a_retryable_failure_and_success_has_no_stale_error(self):
        job = {'job_id': 'j', 'job_kind': 'template_parse', 'status': 'RECONCILING',
            'error_code': 'HERMES_UPSTREAM_RESULT_UNKNOWN'}
        task = project_template_task(job, 'j')
        self.assertIn('不会自动重发', task['failure']['action'])
        job['status'] = 'COMPLETED'
        self.assertIsNone(project_template_task(job, 'j')['failure'])
