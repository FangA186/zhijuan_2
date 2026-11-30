import time
from unittest import TestCase
from unittest.mock import Mock, patch
from services.agent_runtime.dsh.adapter import DshAgentAdapter
from services.agent_runtime.dsh.session_tracker import SessionTurnTracker
from services.agent_runtime.failure_messages import failure_message
from tests.test_dsh_adapter import _req
from tests.test_requirements_worker import RequirementsWorkerTests
from reference_code.adapter_contract import RunResult


class ProviderFailures(TestCase):
    def test_transport_failure_has_a_distinct_safe_message(self):
        from services.agent_runtime.dsh.terminal_failure import terminal_failure_code
        code=terminal_failure_code('error', {'error': {'code': 'TRANSPORT', 'message': 'upstream failure'}})
        self.assertEqual(code,'DSH_PROVIDER_TRANSPORT_ERROR')
        self.assertIn('连接异常',failure_message(code,'fallback'))

    def test_real_402_terminal_is_not_decoded_as_empty_json(self):
        tracker = SessionTurnTracker('s1', 's1', lambda _: None)
        tracker.handle('session.event', {'sessionId': 's1', 'event': {
            'type': 'turn/end', 'data': {'reason': {'kind': 'error', 'error': {
                'message': 'Insufficient Balance (request_id: synthetic)', 'code': 'QUOTA', 'status': 402}}}}})
        with patch('services.agent_runtime.dsh.turn_wait.wait_turn'), \
                patch('services.agent_runtime.validation.final_payload.decode_final_payload', side_effect=AssertionError('must not decode provider failure')):
            result = DshAgentAdapter()._wait(Mock(), tracker, _req(task_ref='s1'),
                lambda _: None, lambda: False, time.time() + 30)
        self.assertEqual(result.status, 'FAILED')
        self.assertEqual(result.error_code, 'DSH_PROVIDER_BALANCE_INSUFFICIENT')
        self.assertIsNone(result.payload)
        self.assertIn('HTTP 402', failure_message(result.error_code, 'fallback'))

    def test_provider_failure_never_starts_a_requirements_repair(self):
        job, runtime, _ = RequirementsWorkerTests().run_worker([
            RunResult('FAILED', None, (), {}, 'DSH_PROVIDER_BALANCE_INSUFFICIENT')])
        self.assertEqual(job['status'], 'FAILED')
        self.assertEqual(runtime.run.call_count, 1)
        self.assertIn('余额不足', job['error'])
