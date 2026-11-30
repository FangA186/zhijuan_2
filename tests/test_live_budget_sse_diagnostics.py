"""Malformed provider frames must drain terminal accounting without public success."""
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from tests.test_live_budget_responses_eof import _Handler, _Proxy, _Response, _event
from tools.live_budget_stream import serve_stream
from tools.live_budget_sse import encode_public_sse_frame, safe_diagnostics


class SseDiagnosticsTests(unittest.TestCase):
    def invoke(self, frames):
        handler, log = _Handler(), io.StringIO()
        with redirect_stdout(log), \
                patch('tools.live_budget_stream.reserve', return_value=1025), \
                patch('tools.live_budget_stream.bind_receipt'), \
                patch('tools.live_budget_stream.record_result') as record, \
                patch('tools.live_budget_stream.urllib.request.urlopen', return_value=_Response(frames)) as transport:
            serve_stream(handler, _Proxy(), b'{}')
        transport.assert_called_once()
        return handler.wfile.getvalue(), record.call_args.args, log.getvalue()

    @staticmethod
    def terminal():
        return _event('response.completed', {'id': 'resp-safe-1', 'model': 'gpt-6.1-sol',
            'status': 'completed', 'usage': {'input_tokens': 7, 'output_tokens': 3, 'total_tokens': 10},
            'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': 'must-not-forward'}]}]})

    def test_bad_json_then_terminal_retains_usage_but_never_succeeds(self):
        bad = b'data: {"private":"SECRET_PROMPT_AND_KEY"\n'
        terminal = self.terminal()
        output, record, log = self.invoke([bad, b'\n', terminal, b'\n'])
        self.assertEqual(record[2:4], ('INVALID_OUTPUT', 200))
        metadata = json.loads(record[4])
        self.assertEqual(metadata['usage'], {'prompt_tokens': 7, 'completion_tokens': 3, 'total_tokens': 10})
        self.assertEqual(metadata['provider_request_id'], 'resp-safe-1')
        self.assertEqual(metadata['provider_error_code'], 'invalid_json')
        self.assertIn(b'invalid_provider_event', output)
        self.assertNotIn(b'response.completed', output)
        self.assertNotIn(b'must-not-forward', output)
        self.assertNotIn('SECRET_PROMPT_AND_KEY', log + output.decode() + record[4].decode())
        diagnostic = json.loads(log.splitlines()[-1])
        self.assertEqual(diagnostic['reason'], 'invalid_json')
        self.assertEqual(diagnostic['frames'], 2)
        self.assertEqual(diagnostic['bytes'], len(bad) + len(terminal) + 2)
        self.assertEqual(diagnostic['terminal_event'], 'response.completed')

    def test_bad_json_then_eof_keeps_unknown_usage_and_zero_is_never_inferred(self):
        output, record, log = self.invoke([b'data: bad-json-SECRET\n', b'\n'])
        self.assertEqual(record[2:4], ('UNKNOWN', 200))
        metadata = json.loads(record[4])
        self.assertEqual(metadata['usage'], {})
        self.assertIsNone(metadata['provider_request_id'])
        self.assertEqual(json.loads(log.splitlines()[-1])['protocol_errors'], 1)
        self.assertNotIn('SECRET', log + output.decode())

    def test_non_object_missing_type_and_bad_utf8_have_safe_reason_codes(self):
        cases = [(b'[]', 'non_object_event'), (b'{}', 'missing_event_type'),
                 (b'"scalar"', 'non_object_event'), (b'\xff', 'invalid_utf8')]
        for raw, reason in cases:
            with self.subTest(reason=reason):
                diagnostics = {}
                output = encode_public_sse_frame([b'data: ' + raw + b'\n', b'\n'], diagnostics)
                self.assertIn(b'invalid_provider_event', output)
                self.assertEqual(safe_diagnostics(diagnostics)['reason'], reason)

    def test_multiple_bad_frames_emit_error_once_and_keep_draining(self):
        output, record, log = self.invoke([b'data: invalid\n', b'\n', b'data: []\n', b'\n',
                                           self.terminal(), b'\n'])
        self.assertEqual(output.count(b'invalid_provider_event'), 1)
        self.assertEqual(record[2], 'INVALID_OUTPUT')
        self.assertEqual(json.loads(log.splitlines()[-1])['protocol_errors'], 2)

    def test_unknown_event_type_never_enters_diagnostics(self):
        diagnostics = {}
        encode_public_sse_frame([b'data: {"type":"SECRET_KEY"}\n', b'\n'], diagnostics)
        safe = safe_diagnostics(diagnostics)
        self.assertEqual(safe['last_event_type'], 'unrecognized')
        self.assertNotIn('SECRET', json.dumps(safe))

    def test_terminal_shape_errors_do_not_assert_completion(self):
        for response in (None, [], {'status': 'failed'}):
            with self.subTest(response=response):
                diagnostics = {}
                event = json.dumps({'type': 'response.completed', 'response': response}).encode()
                encode_public_sse_frame([b'data: ' + event], diagnostics)
                self.assertTrue(diagnostics['protocol_error'])
                self.assertIsNone(diagnostics.get('terminal_event'))

    def test_multiline_data_is_joined_by_sse_newlines(self):
        diagnostics = {}
        output = encode_public_sse_frame([b'data: {"type":"response.output_text.delta",\n',
                                          b'data: "delta":"{}"}\n', b'\n'], diagnostics)
        self.assertIn(b'response.output_text.delta', output)
        self.assertFalse(diagnostics.get('protocol_error', False))

    def test_valid_terminal_after_bad_frame_survives_client_disconnect(self):
        handler = _Handler()
        handler.wfile = unittest.mock.Mock()
        handler.wfile.write.side_effect = BrokenPipeError
        with patch('tools.live_budget_stream.reserve', return_value=1), \
                patch('tools.live_budget_stream.bind_receipt'), \
                patch('tools.live_budget_stream.record_result') as record, \
                patch('tools.live_budget_stream.urllib.request.urlopen', return_value=_Response([
                    b'data: []\n', b'\n', self.terminal(), b'\n'])), redirect_stdout(io.StringIO()):
            serve_stream(handler, _Proxy(), b'{}')
        self.assertEqual(record.call_args.args[2], 'INVALID_OUTPUT')
        self.assertEqual(json.loads(record.call_args.args[4])['usage']['total_tokens'], 10)

    def test_created_response_id_survives_bad_frame_and_eof(self):
        created = _event('response.created', {'id': 'resp-created', 'model': 'gpt-6.1-sol'})
        _, record, _ = self.invoke([created, b'\n', b'data: invalid\n', b'\n'])
        self.assertEqual(record[2], 'UNKNOWN')
        metadata = json.loads(record[4])
        self.assertEqual(metadata['provider_request_id'], 'resp-created')
        self.assertEqual(metadata['usage'], {})

    def test_transport_failure_keeps_accounting_already_seen(self):
        class BrokenResponse(_Response):
            def __iter__(self):
                yield SseDiagnosticsTests.terminal()
                yield b'\n'
                raise OSError('SECRET_TRANSPORT_MESSAGE')
        handler, log = _Handler(), io.StringIO()
        with redirect_stdout(log), patch('tools.live_budget_stream.reserve', return_value=1), \
                patch('tools.live_budget_stream.bind_receipt'), \
                patch('tools.live_budget_stream.record_result') as record, \
                patch('tools.live_budget_stream.urllib.request.urlopen', return_value=BrokenResponse([])):
            serve_stream(handler, _Proxy(), b'{}')
        self.assertEqual(record.call_args.args[2], 'UNKNOWN')
        metadata = json.loads(record.call_args.args[4])
        self.assertEqual(metadata['usage']['total_tokens'], 10)
        self.assertNotIn('SECRET_TRANSPORT_MESSAGE', log.getvalue())
        self.assertEqual(json.loads(log.getvalue().splitlines()[-1])['reason'], 'transport_error')

    def test_oversized_frame_is_rejected_without_content_logging(self):
        diagnostics = {}
        with patch('tools.live_budget_sse.MAX_FRAME_BYTES', 8):
            output = encode_public_sse_frame([b'data: SECRET_PAYLOAD_TOO_LONG'], diagnostics)
        self.assertIn(b'invalid_provider_event', output)
        self.assertEqual(safe_diagnostics(diagnostics)['reason'], 'frame_too_large')
        self.assertNotIn('SECRET', json.dumps(safe_diagnostics(diagnostics)))

    def test_escaped_unpaired_surrogate_becomes_safe_protocol_error(self):
        diagnostics = {}
        output = encode_public_sse_frame([b'data: {"type":"response.output_text.delta","delta":"\\ud800"}'], diagnostics)
        self.assertIn(b'invalid_provider_event', output)
        self.assertEqual(safe_diagnostics(diagnostics)['reason'], 'invalid_utf8')

    def test_provider_error_then_completed_still_fails_without_private_content(self):
        event = {'type': 'error', 'error': {'message': 'SECRET_PRIVATE_ERROR'}}
        bad = b'data: ' + json.dumps(event).encode()
        output, record, log = self.invoke([bad, b'\n', self.terminal(), b'\n'])
        self.assertEqual(record[2], 'INVALID_OUTPUT')
        self.assertNotIn(b'response.completed', output)
        self.assertNotIn('SECRET_PRIVATE', output.decode() + log)
        self.assertEqual(json.loads(record[4])['usage']['total_tokens'], 10)

    def test_stream_discards_oversized_frame_until_delimiter_then_reads_terminal(self):
        big, tail = b'data: ' + b'X' * 1024 + b'\n', b'ignored-secret-tail\n'
        with patch('tools.live_budget_stream.MAX_FRAME_BYTES', 512), \
                patch('tools.live_budget_sse.MAX_FRAME_BYTES', 512):
            output, record, log = self.invoke([big, tail, b'\n', self.terminal(), b'\n'])
        diagnostic = json.loads(log.splitlines()[-1])
        self.assertEqual(diagnostic['protocol_errors'], 1)
        self.assertEqual(diagnostic['frames'], 2)
        self.assertEqual(diagnostic['bytes'], len(big) + len(tail) + len(self.terminal()) + 2)
        self.assertEqual(record[2], 'INVALID_OUTPUT')
        self.assertEqual(json.loads(record[4])['usage']['total_tokens'], 10)
        self.assertNotIn(b'ignored-secret-tail', output)
