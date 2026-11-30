"""Provider terminal failures are known outcomes, never successful partial JSON."""
import json
from tests.test_live_budget_responses_eof import ResponsesEofTests, _event


class TerminalClassificationTests(ResponsesEofTests):
    def test_failed_terminal_preserves_unknown_cost_without_accepting_output(self):
        _, record = self.invoke([_event('response.failed', {
            'id': 'resp-fail', 'status': 'failed', 'error': {'code': 'server_error'}})])
        args = record.call_args.args
        assert args[2] == 'UPSTREAM_ERROR'
        receipt = json.loads(args[4])
        assert receipt['usage'] == {}
        assert receipt['finish_reason'] == 'failed'

    def test_incomplete_is_truncated_not_a_timeout_or_success(self):
        _, record = self.invoke([_event('response.incomplete', {
            'id': 'resp-limit', 'status': 'incomplete',
            'incomplete_details': {'reason': 'max_output_tokens'},
            'usage': {'input_tokens': 5, 'output_tokens': 4096, 'total_tokens': 4101}})])
        args = record.call_args.args
        assert args[2] == 'TRUNCATED_OUTPUT'
        receipt = json.loads(args[4])
        assert receipt['finish_reason'] == 'max_output_tokens'
        assert receipt['usage']['total_tokens'] == 4101

    def test_malformed_terminal_remains_unknown(self):
        _, record = self.invoke([_event('response.failed', {'status': 'completed'})])
        assert record.call_args.args[2] == 'UNKNOWN'


def test_planner_has_bound_receipt_and_room_for_structured_blueprint():
    from unittest.mock import patch
    from tools.live_budget_proxy import BudgetProxy
    from tools.live_budget_responses import trusted_run_ref
    body = {'model': 'gpt-5.6-sol', 'instructions': 'Role: planner.\nRun-Ref: planner-test',
            'input': '{}', 'max_output_tokens': 4096}
    with patch.dict('os.environ', {'ZHIJUAN_GPT_MODEL_ID':'gpt-5.6-sol'}), patch('tools.live_budget_proxy.transition'), patch('tools.live_budget_responses.output_schema', return_value={'type':'object'}):
        status, payload = BudgetProxy(None, 'internal', 'upstream').prepare(
            '/v1/responses', 'Bearer internal', json.dumps(body).encode())
    assert status == 200
    prepared = json.loads(payload)
    assert prepared['max_output_tokens'] == 65536
    assert trusted_run_ref(prepared) == 'planner-test'
