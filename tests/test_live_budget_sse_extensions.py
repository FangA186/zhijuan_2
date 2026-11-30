"""SDK 2.24.0 event extensions are ignored privately, never protocol failures."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from tests.test_live_budget_responses_eof import _Handler, _Proxy, _Response, _event
from tools.live_budget_stream import serve_stream
from tools.live_budget_sse import encode_public_sse_frame, safe_diagnostics

PRIVATE = 'SENTINEL_PRIVATE_THOUGHT_AND_KEY'


class SseExtensionTests(unittest.TestCase):
    def invoke(self, frames):
        handler, log = _Handler(), io.StringIO()
        with redirect_stdout(log), patch('tools.live_budget_stream.reserve', return_value=1027), \
                patch('tools.live_budget_stream.bind_receipt'), \
                patch('tools.live_budget_stream.record_result') as record, \
                patch('tools.live_budget_stream.urllib.request.urlopen', return_value=_Response(frames)) as transport:
            serve_stream(handler, _Proxy(), b'{}')
        transport.assert_called_once()
        return handler.wfile.getvalue(), record.call_args.args, [json.loads(line) for line in log.getvalue().splitlines()]

    @staticmethod
    def terminal():
        return _event('response.completed', {'id': 'resp-synthetic-terminal', 'model': 'gpt-6.1-sol',
            'status': 'completed', 'usage': {'input_tokens': 32, 'output_tokens': 12, 'total_tokens': 44},
            'output': [{'type': 'message', 'role': 'assistant',
                        'content': [{'type': 'output_text', 'text': '{"synthetic":true}'}]}]})

    def test_sdk_reasoning_text_delta_done_then_terminal_preserves_success_privately(self):
        # Shape from deployed openai 2.24.0 ResponseReasoningText{Delta,Done}Event.
        frames = [_event('response.created', {'id': 'resp-synthetic-terminal'}), b'\n',
                  _event('response.reasoning_text.delta', item_id='rs-synthetic', output_index=0,
                         content_index=0, delta=PRIVATE, sequence_number=2), b'\n',
                  _event('response.reasoning_text.done', item_id='rs-synthetic', output_index=0,
                         content_index=0, text=PRIVATE, sequence_number=3), b'\n',
                  self.terminal(), b'\n']
        output, record, logs = self.invoke(frames)
        self.assertEqual(record[2:4], ('SUCCEEDED', 200))
        self.assertIn(b'response.completed', output)
        self.assertEqual(json.loads(record[4])['usage']['total_tokens'], 44)
        self.assertEqual(logs[-1]['ignored_events'], 2)
        self.assertEqual(logs[-1]['ignored_event_family'], 'reasoning')
        self.assertNotIn(PRIVATE, output.decode() + json.dumps(logs) + record[4].decode())

    def test_unknown_metadata_extensions_are_dropped_and_cannot_poison_completion(self):
        for name in ('response.queued', 'response.output_text.annotation.added', 'response.future_metadata', 'custom.private'):
            with self.subTest(name=name):
                event = _event(name, reasoning=PRIVATE, response={'id': PRIVATE, 'usage': {
                    'input_tokens': 999, 'output_tokens': 999, 'total_tokens': 1998}})
                output, record, logs = self.invoke([event, b'\n', self.terminal(), b'\n'])
                self.assertEqual(record[2], 'SUCCEEDED')
                self.assertEqual(json.loads(record[4])['usage']['total_tokens'], 44)
                self.assertEqual(json.loads(record[4])['provider_request_id'], 'resp-synthetic-terminal')
                self.assertNotIn(PRIVATE, output.decode() + json.dumps(logs) + record[4].decode())
                self.assertNotIn(name, output.decode())
                self.assertEqual(logs[-1]['ignored_events'], 1)

    def test_any_reasoning_prefix_version_is_private_and_not_an_error(self):
        diagnostics = {}
        for name in ('response.reasoning.delta', 'response.reasoning_vfuture.private', 'response.reasoning_summary_text.delta', 'response.reasoning.error'):
            output = encode_public_sse_frame([_event(name, delta=PRIVATE)], diagnostics)
            self.assertEqual(output, b'')
        self.assertFalse(diagnostics.get('protocol_error', False))
        self.assertEqual(safe_diagnostics(diagnostics)['ignored_events'], 4)
        self.assertEqual(safe_diagnostics(diagnostics)['ignored_event_family'], 'reasoning')

    def test_only_ignored_events_without_real_terminal_still_stays_unknown(self):
        output, record, logs = self.invoke([_event('response.reasoning_text.delta', delta=PRIVATE), b'\n'])
        self.assertEqual(record[2], 'UNKNOWN')
        self.assertEqual(json.loads(record[4])['usage'], {})
        self.assertEqual(output, b'')
        self.assertEqual(logs[-1]['reason'], 'missing_terminal')

    def test_unknown_error_family_still_blocks_later_completion(self):
        for name in ('response.error', 'error.future', 'custom.error'):
            output, record, _ = self.invoke([_event(name, message=PRIVATE), b'\n', self.terminal(), b'\n'])
            self.assertEqual(record[2], 'INVALID_OUTPUT')
            self.assertNotIn(b'response.completed', output)
            self.assertNotIn(PRIVATE.encode(), output)

    def test_malformed_terminal_after_ignored_metadata_still_fails(self):
        frames = [_event('response.future_metadata', reasoning=PRIVATE), b'\n',
                  _event('response.completed', response={'status': 'failed'}), b'\n']
        output, record, logs = self.invoke(frames)
        self.assertEqual(record[2], 'UNKNOWN')
        self.assertIn(b'invalid_provider_event', output)
        self.assertEqual(logs[-1]['reason'], 'invalid_terminal_status')
