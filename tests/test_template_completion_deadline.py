"""Local admission expiry is terminal; missing external receipts remain uncertain."""
import unittest
from unittest.mock import Mock, patch

from reference_code.adapter_contract import RunResult
from services.workbench.completion_runtime import TemplateCompletionRuntime
from services.workbench.completion_worker import run_template_completion


def expired_job():
    return {'job_id': 'j', 'status': 'RECONCILING', 'version': 2,
            'started_at': '2026-10-19T14:53:08+00:00',
            'deadline_utc': '2026-10-19T14:50:20+00:00', 'usage': {},
            'template_completion': {'teacher_text': ''}}


class TemplateCompletionDeadlineTests(unittest.TestCase):
    def test_expired_before_start_never_calls_transport_or_model(self):
        adapter = Mock()
        runtime = TemplateCompletionRuntime(adapter)
        for method in ('run', 'reconcile'):
            args = (expired_job(), {}, '', Mock(), Mock()) if method == 'run' else (expired_job(), {}, '')
            result = getattr(runtime, method)(*args)
            self.assertEqual(result.status, 'FAILED')
            self.assertEqual(result.error_code, 'DEADLINE_EXPIRED_BEFORE_ADMISSION')
        adapter.run_stage.assert_not_called()
        adapter.get_terminal.assert_not_called()

    def test_missing_run_without_proof_remains_unknown(self):
        for changes in ({'started_at': '2026-10-19T14:49:20+00:00'},
                        {'started_at': None}, {'deadline_utc': 'invalid'},
                        {'started_at': '2026-10-19T14:53:08'}, {'usage': {'prompt_tokens': 1}}):
            with self.subTest(changes=changes):
                adapter = Mock()
                result = TemplateCompletionRuntime(adapter).reconcile({**expired_job(), **changes}, {}, '')
                self.assertEqual(result.status, 'UNKNOWN')
                adapter.get_terminal.assert_not_called()

    def test_existing_run_still_gets_read_only_reconciliation(self):
        adapter = Mock()
        adapter.get_terminal.return_value = None
        result = TemplateCompletionRuntime(adapter).reconcile(
            {**expired_job(), 'hermes_run_id': 'run_original'}, {}, '')
        self.assertEqual(result.status, 'UNKNOWN')
        adapter.get_terminal.assert_called_once_with('run_original')
        adapter.run_stage.assert_not_called()

    def test_worker_finishes_only_explicit_pre_admission_expiry(self):
        for status, code, terminal in (
                ('TIMED_OUT', 'DEADLINE_EXPIRED_BEFORE_ADMISSION', True),
                ('TIMED_OUT', 'HERMES_TIMEOUT', False),
                ('UNKNOWN', 'HERMES_RECONCILE_RUN_ID_MISSING', False)):
            with self.subTest(code=code):
                repo = Mock()
                repo.get_by_job_id.return_value = expired_job()
                runtime = Mock()
                runtime.reconcile.return_value = RunResult(status, None, (), {}, code)
                with patch('services.workbench.completion_worker._context', return_value={}), \
                     patch('services.workbench.command_worker._finish') as finish, \
                     patch('services.workbench.command_worker._replace') as replace:
                    run_template_completion('j', repository=repo, runtime=runtime, reconcile=True)
                if terminal:
                    self.assertEqual(finish.call_args.args[2], 'FAILED')
                    self.assertEqual(finish.call_args.kwargs['diagnostic_code'],
                                     'TEMPLATE_COMPLETION_DEADLINE_EXPIRED')
                else:
                    finish.assert_not_called()
                    self.assertEqual(replace.call_args.kwargs['status'], 'RECONCILING')


if __name__ == '__main__':
    unittest.main()
