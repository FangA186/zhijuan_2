import io
import json
import unittest
from unittest.mock import Mock, patch

from tools.deepseek_json_contract import (
    COMMAND_FUNCTION_NAME, FUNCTION_NAME, STRUCTURE_FUNCTION_NAME, prepare_strict_request,
)
from tools.live_budget_stream import output_chunks, serve_stream


def _frames(function_name=None, content=None):
    if function_name:
        delta = {'tool_calls': [{'index': 0, 'function': {
            'name': function_name, 'arguments': json.dumps({'ok': True})}}]}
        finish = 'tool_calls'
    else:
        delta, finish = {'content': content or json.dumps({'ok': True})}, 'stop'
    yield b'data: ' + json.dumps({'id': 'synthetic', 'model': 'deepseek-flash',
        'choices': [{'index': 0, 'delta': delta, 'finish_reason': finish}],
        'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}}).encode()
    yield b'data: [DONE]'


class _Response:
    status = 200
    headers = {'Content-Type': 'text/event-stream'}

    def __init__(self, frames):
        self.frames = list(frames)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def __iter__(self):
        return iter(self.frames)


class _Handler:
    path = '/v1/chat/completions'
    headers = {'Authorization': 'Bearer test'}

    def __init__(self):
        self.output = io.BytesIO()
        self.wfile = self.output

    def send_response(self, _status):
        pass

    def send_header(self, *_args):
        pass

    def end_headers(self):
        pass

    def _send_json(self, *_args):
        pass


class _Proxy:
    ledger = object()
    upstream_key = 'test-only'

    def __init__(self, body):
        self.prepared = json.dumps(prepare_strict_request(body)).encode()

    def prepare(self, *_args):
        return 200, self.prepared


class StreamFunctionContractTests(unittest.TestCase):
    def invoke(self, role, function_name):
        body = {'model': 'deepseek-flash', 'stream': True,
                'messages': [{'role': 'system', 'content': f'Role: {role}.'},
                             {'role': 'user', 'content': '{}'}]}
        handler = _Handler()
        with patch('tools.live_budget_stream.reserve', return_value='receipt'), \
                patch('tools.live_budget_stream.bind_receipt'), \
                patch('tools.live_budget_stream.record_result') as record, \
                patch('tools.live_budget_stream.RawCapture', return_value=Mock()), \
                patch('tools.live_budget_stream.urllib.request.urlopen',
                      return_value=_Response(_frames(function_name))):
            serve_stream(handler, _Proxy(body), b'{}')
        return handler, record

    def test_serve_stream_accepts_each_new_role_function_from_prepared_request(self):
        for role, function_name in (
            ('template_structure_parser', STRUCTURE_FUNCTION_NAME),
            ('workbench_command', COMMAND_FUNCTION_NAME),
        ):
            with self.subTest(role=role):
                handler, record = self.invoke(role, function_name)
                self.assertIn(b'"content": "{\\"ok\\": true}"', handler.output.getvalue())
                self.assertEqual(record.call_args.args[2:4], ('SUCCEEDED', 200))

    def test_decoder_rejects_the_other_role_function(self):
        cases = ((STRUCTURE_FUNCTION_NAME, COMMAND_FUNCTION_NAME),
                 (COMMAND_FUNCTION_NAME, STRUCTURE_FUNCTION_NAME))
        for expected, actual in cases:
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(ValueError, 'unexpected_function'):
                    list(output_chunks(_frames(actual), expected_function=expected, require_function=True))

    def test_new_roles_reject_plain_content_json(self):
        for expected in (STRUCTURE_FUNCTION_NAME, COMMAND_FUNCTION_NAME):
            with self.subTest(expected=expected):
                with self.assertRaisesRegex(ValueError, 'invalid_output'):
                    list(output_chunks(_frames(content='unused'), expected_function=expected,
                                       require_function=True))

    def test_legacy_function_and_content_fallback_remain_compatible(self):
        self.assertEqual(len(list(output_chunks(_frames(FUNCTION_NAME)))), 2)
        self.assertEqual(len(list(output_chunks(_frames()))), 2)


if __name__ == '__main__':
    unittest.main()
