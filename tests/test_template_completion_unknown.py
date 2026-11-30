"""A missing provider terminal frame remains unknown through read-only reconciliation."""
import unittest
from unittest.mock import Mock

from services.hermes_adapter.run_stream import terminal_failure
from services.workbench.completion_runtime import TemplateCompletionRuntime


MISSING_TERMINAL = 'Codex Responses stream did not emit a terminal response'


class TemplateCompletionUnknownTests(unittest.TestCase):
    def test_missing_provider_terminal_is_unknown_even_when_native_failed(self):
        usage = {'prompt_tokens': 12}
        result = terminal_failure({'status': 'failed', 'error': MISSING_TERMINAL}, usage)
        self.assertEqual(result.status, 'UNKNOWN')
        self.assertEqual(result.error_code, 'HERMES_PROVIDER_RECONCILE')
        self.assertEqual(result.usage, usage)

    def test_reconciliation_preserves_upstream_unknown_without_replay(self):
        for error in (MISSING_TERMINAL, 'HTTP 502: upstream_result_unknown'):
            for status in ('failed', 'cancelled', 'interrupted'):
                with self.subTest(error=error, status=status):
                    adapter = Mock()
                    adapter.get_terminal.return_value = {
                        'run_id': 'run_original', 'status': status, 'error': error,
                        'usage': {'prompt_tokens': 12}}
                    result = TemplateCompletionRuntime(adapter).reconcile(
                        {'hermes_run_id': 'run_original'}, {}, '')
                    self.assertEqual(result.status, 'UNKNOWN')
                    self.assertEqual(result.usage, {'prompt_tokens': 12})
                    adapter.get_terminal.assert_called_once_with('run_original')
                    adapter.run_stage.assert_not_called()

    def test_known_failure_stays_failed(self):
        for error, code in [('provider_output_truncated', 'HERMES_OUTPUT_TRUNCATED'),
                            ('provider_stream_invalid_json', 'HERMES_OUTPUT_INVALID'),
                            ('model rejected request', 'HERMES_FAILED')]:
            with self.subTest(error=error):
                result = terminal_failure({'error': error}, {})
                self.assertEqual(result.status, 'FAILED')
                self.assertEqual(result.error_code, code)

    def test_reconciliation_keeps_original_known_failure_code(self):
        adapter = Mock()
        adapter.get_terminal.return_value = {
            'run_id': 'run_original', 'status': 'failed', 'error': 'model rejected request'}
        result = TemplateCompletionRuntime(adapter).reconcile({'hermes_run_id': 'run_original'}, {}, '')
        self.assertEqual(result.status, 'FAILED')
        self.assertEqual(result.error_code, 'HERMES_RECONCILED_TERMINAL')
