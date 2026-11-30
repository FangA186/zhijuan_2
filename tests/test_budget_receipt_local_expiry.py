"""Only the exact trusted pre-POST timeout bypasses external receipt reconciliation."""
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import Mock
from reference_code.adapter_contract import RunResult
from services.hermes_adapter.budget_receipt import attach_budget_receipt


class LocalExpiryReceiptTests(unittest.TestCase):
    def request(self, deadline=None):
        return SimpleNamespace(task_ref='workbench-structure-job', role='template_structure_parser',
            model_id='gpt-6.1-sol', deadline_utc=deadline or
            (datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat())

    def attach(self, request, result, get):
        return attach_budget_receipt(request, result, settings=SimpleNamespace(
            budget_proxy_token='test', budget_internal_url='http://budget/internal/budget'), http_get=get)

    def test_exact_local_expiry_is_explicit_failure_without_receipt_or_zero_usage(self):
        get = Mock()
        result = self.attach(self.request(), RunResult('TIMED_OUT', None, (), {},
            'DEADLINE_EXPIRED_BEFORE_ADMISSION'), get)
        get.assert_not_called()
        self.assertEqual(result.status, 'FAILED')
        self.assertEqual(result.error_code, 'HERMES_DEADLINE_EXPIRED_BEFORE_ADMISSION')
        self.assertEqual(result.usage, {})

    def test_real_http_runner_pre_post_guard_survives_receipt_mapping(self):
        from services.hermes_adapter.http_runner import execute_stage
        request = self.request()
        request.provider = 'custom:totokens'
        adapter = SimpleNamespace(_cancelled=set(), base_url='http://gateway', api_key='test',
                                  _request=Mock())
        result = execute_stage(adapter, request, Mock(), lambda: False, Mock())
        self.assertEqual(result.error_code, 'DEADLINE_EXPIRED_BEFORE_ADMISSION')
        adapter._request.assert_not_called()
        get = Mock()
        result = self.attach(request, result, get)
        self.assertEqual(result.status, 'FAILED')
        get.assert_not_called()

    def test_network_unknown_usage_ids_payload_or_nonexpired_cannot_use_local_exception(self):
        cases = [RunResult('UNKNOWN', None, (), {}, 'HERMES_ADMISSION_UNKNOWN'),
            RunResult('TIMED_OUT', None, (), {}, 'HERMES_TIMEOUT'),
            RunResult('TIMED_OUT', None, ('provider',), {}, 'DEADLINE_EXPIRED_BEFORE_ADMISSION'),
            RunResult('TIMED_OUT', None, (), {'prompt_tokens': 1}, 'DEADLINE_EXPIRED_BEFORE_ADMISSION'),
            RunResult('TIMED_OUT', {'output': 'present'}, (), {}, 'DEADLINE_EXPIRED_BEFORE_ADMISSION')]
        for result in cases:
            get = Mock(return_value=SimpleNamespace(status_code=404))
            self.assertEqual(self.attach(self.request(), result, get).status, 'UNKNOWN')
            get.assert_called()
        for deadline in ['invalid', (datetime.now(timezone.utc)+timedelta(hours=1)).isoformat()]:
            get = Mock(return_value=SimpleNamespace(status_code=404))
            result = self.attach(self.request(deadline), RunResult('TIMED_OUT', None, (), {},
                'DEADLINE_EXPIRED_BEFORE_ADMISSION'), get)
            self.assertEqual(result.status, 'UNKNOWN')
