"""Safe HTTP phase/error classification without real network or production data."""
import io
import json
import unittest
import urllib.error
from contextlib import redirect_stdout
from unittest.mock import patch
from tests.test_live_budget_responses_eof import _Handler, _Proxy, _Response, _event
from tools.live_budget_stream import serve_stream
from tools.live_budget_http_diagnostics import capture_error, capture_headers, safe_transport


class HttpDiagnosticsTests(unittest.TestCase):
    def invoke(self, response=None, error=None):
        handler, log = unittest.mock.Mock(), io.StringIO()
        handler.path, handler.headers = '/responses', {'Authorization': 'Bearer fixture'}
        handler.wfile = io.BytesIO()
        with redirect_stdout(log), patch('tools.live_budget_stream.reserve', return_value=1027), \
                patch('tools.live_budget_stream.bind_receipt'), \
                patch('tools.live_budget_stream.record_result') as record, \
                patch('tools.live_budget_stream.urllib.request.urlopen', return_value=response, side_effect=error) as call:
            serve_stream(handler, _Proxy(), b'{}')
        call.assert_called_once()
        return handler, record.call_args.args, [json.loads(line) for line in log.getvalue().splitlines()]

    def test_http_open_phase_has_actual_size_status_contenttype_and_distinct_trace(self):
        response = _Response([_event('response.completed', {'id': 'resp-real', 'usage': {
            'input_tokens': 1, 'output_tokens': 2, 'total_tokens': 3}}), b'\n'])
        response.headers = {'Content-Type': 'text/event-stream; charset=utf-8',
                            'x-request-id': 'req-http-trace', 'cf-ray': 'abc123-HKG'}
        _, record, logs = self.invoke(response)
        self.assertEqual([r['phase'] for r in logs], ['before_open', 'headers_received', 'stream_consumed'])
        self.assertGreater(logs[0]['prepared_bytes'], 0)
        self.assertEqual(logs[1]['http_status'], 200)
        self.assertEqual(logs[1]['content_type'], 'text/event-stream')
        self.assertEqual(logs[1]['x_request_id'], 'req-http-trace')
        self.assertEqual(logs[1]['cf_ray'], 'abc123-HKG')
        metadata = json.loads(record[4])
        self.assertEqual(metadata['provider_request_id'], 'resp-real')
        self.assertNotIn('req-http-trace', record[4].decode())
        self.assertNotIn('abc123-HKG', record[4].decode())

    def test_http200_then_read_failure_retains_http200_and_phase(self):
        class Broken(_Response):
            def __iter__(self): raise OSError('SECRET_MESSAGE')
        _, record, logs = self.invoke(Broken([]))
        self.assertEqual(record[2:4], ('UNKNOWN', 200))
        self.assertEqual(logs[-1]['phase'], 'stream_reading')
        self.assertNotIn('SECRET_MESSAGE', json.dumps(logs))

    def test_non_sse_json_error_is_bounded_classified_and_never_forwarded(self):
        response = _Response([])
        response.headers = {'Content-Type': 'application/json'}
        raw = json.dumps({'error': {'type': 'invalid_request_error', 'code': 'invalid_json_schema',
                                  'param': 'text.format.schema', 'message': 'SECRET_JSON_BODY'}}).encode()
        response.read = unittest.mock.Mock(return_value=raw)
        handler, record, logs = self.invoke(response)
        response.read.assert_called_once_with(8193)
        self.assertEqual(record[2:4], ('UNKNOWN', 200))
        self.assertEqual(json.loads(record[4])['provider_error_code'], 'invalid_json_schema')
        self.assertEqual(logs[-1]['provider_error_param'], 'text.format.schema')
        self.assertNotIn('SECRET_JSON_BODY', json.dumps(logs) + record[4].decode() + str(handler._send_json.call_args))
        self.assertEqual(handler._send_json.call_args.args[0], 502)
        self.assertEqual(handler.wfile.getvalue(), b'')

    def test_html_and_missing_contenttype_never_leak_body_or_imply_zero(self):
        for mime in ('text/html; charset=UTF-8', ''):
            response = _Response([])
            response.headers = {'Content-Type': mime, 'x-request-id': 'SECRET space unsafe'}
            response.read = unittest.mock.Mock(return_value=b'<html>SECRET_KEY</html>')
            handler, record, logs = self.invoke(response)
            self.assertEqual(record[2:4], ('UNKNOWN', 200))
            self.assertEqual(json.loads(record[4])['usage'], {})
            self.assertIsNone(logs[-1]['x_request_id'])
            self.assertNotIn('SECRET', json.dumps(logs) + str(handler._send_json.call_args))

    def test_http400_error_uses_code_whitelist_without_trace_as_response_id(self):
        raw = json.dumps({'error': {'code': 'unsupported_parameter', 'type': 'invalid_request_error',
                                  'param': 'max_output_tokens', 'message': 'SECRET'}}).encode()
        error = urllib.error.HTTPError('http://fixture', 400, 'SECRET_REASON',
                                      {'Content-Type': 'application/json', 'cf-ray': 'trace-edge'}, io.BytesIO(raw))
        _, record, logs = self.invoke(error=error)
        self.assertEqual(record[2:4], ('UPSTREAM_ERROR', 400))
        self.assertEqual(json.loads(record[4])['provider_error_code'], 'unsupported_parameter')
        self.assertIsNone(json.loads(record[4])['provider_request_id'])
        self.assertEqual(logs[-1]['provider_error_param'], 'max_output_tokens')
        self.assertNotIn('SECRET', json.dumps(logs) + record[4].decode())

    def test_sse_error_extracts_whitelist_code_type_param_and_drains(self):
        response = _Response([_event('error', code='invalid_image', param='input', message='SECRET'), b'\n'])
        _, record, logs = self.invoke(response)
        self.assertEqual(record[2:4], ('UNKNOWN', 200))
        self.assertEqual(json.loads(record[4])['provider_error_code'], 'invalid_image')
        self.assertEqual(logs[-1]['provider_error_param'], 'input')
        self.assertNotIn('SECRET', json.dumps(logs) + record[4].decode())

    def test_unknown_error_codes_types_params_never_enter_logs(self):
        diagnostics = {}
        capture_error({'error': {'code': 'SECRET_KEY', 'type': 'PRIVATE_REASON', 'param': {'input': 'SECRET'}}}, diagnostics)
        safe = safe_transport(diagnostics)
        self.assertEqual(safe['provider_error_code'], 'unrecognized')
        self.assertEqual(safe['provider_error_type'], 'unrecognized')
        self.assertEqual(safe['provider_error_param'], 'unrecognized')
        self.assertNotIn('SECRET', json.dumps(safe))

    def test_json_error_without_type_keeps_code_and_fixed_protocol_failure(self):
        response = _Response([b'data: {"error":{"code":"context_length_exceeded","message":"SECRET"}}', b'\n'])
        _, record, logs = self.invoke(response)
        self.assertEqual(json.loads(record[4])['provider_error_code'], 'context_length_exceeded')
        self.assertEqual(logs[-1]['reason'], 'provider_error_event')
        self.assertNotIn('SECRET', json.dumps(logs))

    def test_fixed_gateway_error_prefix_has_safe_shape_code_and_param_only(self):
        payload = b'data: [ERROR] {"error":{"code":"invalid_json_schema","param":"text.format.schema","message":"SECRET"}}'
        _, record, logs = self.invoke(_Response([payload, b'\n']))
        self.assertEqual(record[2:4], ('UNKNOWN', 200))
        self.assertEqual(logs[-1]['body_kind'], 'plain_text')
        self.assertTrue(logs[-1]['observed_gateway_error'])
        self.assertEqual(logs[-1]['provider_error_code'], 'invalid_json_schema')
        self.assertEqual(logs[-1]['provider_error_param'], 'text.format.schema')
        self.assertNotIn('SECRET', json.dumps(logs))

    def test_arbitrary_plaintext_does_not_trigger_gateway_json_extraction(self):
        payload = b'data: explanation {"error":{"code":"invalid_json_schema"}}'
        _, record, logs = self.invoke(_Response([payload, b'\n']))
        self.assertEqual(record[2], 'UNKNOWN')
        self.assertFalse(logs[-1]['observed_gateway_error'])
        self.assertEqual(logs[-1]['provider_error_code'], 'unrecognized')

    def test_non_sse_oversized_json_is_not_parsed_and_body_kind_is_safe(self):
        response = _Response([])
        response.headers = {'Content-Type': 'application/json'}
        response.read = unittest.mock.Mock(return_value=b'{"error":{"code":"invalid_json_schema"},"SECRET":"' + b'x' * 8192)
        _, record, logs = self.invoke(response)
        self.assertEqual(record[2], 'UNKNOWN')
        self.assertTrue(logs[-1]['error_body_truncated'])
        self.assertEqual(logs[-1]['body_kind'], 'json_like')
        self.assertEqual(logs[-1]['provider_error_code'], 'unrecognized')
        self.assertNotIn('SECRET', json.dumps(logs))
