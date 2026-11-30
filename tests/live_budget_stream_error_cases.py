from tests.pg_ledger_fixture import new_ledger, provision_ledger, ledger_bytes, columns as pg_columns
"""Safe persistence for provider streaming HTTP errors."""
import io
import json
import tempfile
import urllib.error
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from tests.live_budget_proxy_shared import *
from tools.live_budget_stream import serve_stream


class _Handler:
    path = "/v1/chat/completions"

    def __init__(self):
        self.headers = {"Authorization": "Bearer internal-token"}
        self.output = io.BytesIO()
        self.response = None
        self.wfile = self.output

    def _send_json(self, status, payload):
        self.response = status, payload

    def send_response(self, status):
        self.response_status = status

    def send_header(self, *_args):
        pass

    def end_headers(self):
        pass


class BudgetStreamErrorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ledger = new_ledger()
        provision_ledger(self.ledger)
        self.proxy = BudgetProxy(self.ledger, "internal-token", "provider-key")
        self.request = body(stream=True, messages=[{"role": "user", "content": "safe test prompt"}])

    def row(self):
        with closing(self.ledger.connect()) as db:
            columns = pg_columns(db, "reservations")
            self.assertTrue({"provider_error_code", "provider_error_type"} <= columns)
            return db.execute("""SELECT status, http_status, prompt_tokens, completion_tokens,
                total_tokens, provider_request_id, provider_error_code, provider_error_type
                FROM reservations ORDER BY id DESC LIMIT 1""").fetchone()

    def counts(self):
        with closing(self.ledger.connect()) as db:
            return db.execute("SELECT calls, reserved_cny FROM budget WHERE name=%s", (RUN_NAME,)).fetchone()

    def http_error(self, status, code="invalid_request", trace="trace-abc123"):
        payload = json.dumps({"error": {
            "type": "invalid_request_error", "code": code,
            "message": "private provider error detail must not be saved",
        }}).encode()
        headers = {"Content-Type": "application/json", "x-ds-trace-id": trace}
        return urllib.error.HTTPError("https://provider.invalid", status, "rejected", headers, io.BytesIO(payload))

    def invoke_http_error(self, status):
        handler = _Handler()
        with patch("tools.live_budget_stream.urllib.request.urlopen", side_effect=self.http_error(status)) as send:
            serve_stream(handler, self.proxy, self.request)
        send.assert_called_once()
        return handler

    def test_known_4xx_rejections_are_persisted_as_upstream_errors(self):
        for status in (400, 429):
            with self.subTest(status=status):
                handler = self.invoke_http_error(status)
                self.assertEqual(handler.response[0], 502)
                self.assertIn(b"upstream_rejected", handler.response[1])
                self.assertNotIn(b"private provider", handler.response[1])
                self.assertEqual(self.row(), ("UPSTREAM_ERROR", status, None, None, None,
                                              "trace-abc123", "invalid_request", "invalid_request_error"))
        self.assertEqual(self.counts(), (2, 2))

    def test_408_and_5xx_remain_unknown_but_keep_safe_provider_receipt(self):
        for status in (408, 500):
            with self.subTest(status=status):
                handler = self.invoke_http_error(status)
                self.assertEqual(handler.response[0], 502)
                self.assertIn(b"upstream_result_unknown", handler.response[1])
                self.assertNotIn(b"private provider", handler.response[1])
                self.assertEqual(self.row(), ("UNKNOWN", status, None, None, None,
                                              "trace-abc123", "invalid_request", "invalid_request_error"))
        self.assertEqual(self.counts(), (2, 2))

    def test_http_error_capture_keeps_metadata_but_not_response_body(self):
        capture_dir = self.root / "raw-capture"
        handler = _Handler()
        with patch.dict("os.environ", {"ZHIJUAN_RAW_API_DIR": str(capture_dir)}), \
                patch("tools.live_budget_stream.urllib.request.urlopen", side_effect=self.http_error(400)):
            serve_stream(handler, self.proxy, self.request)
        captured = (capture_dir / "responses.ndjson").read_text()
        self.assertIn("trace-abc123", captured)
        self.assertIn("invalid_request", captured)
        self.assertNotIn("private provider error detail", captured)
        self.assertNotIn(b"private provider error detail", ledger_bytes(self.ledger))

    def test_stream_interrupt_stays_unknown_and_keeps_observed_request_id(self):
        capture_dir = self.root / "stream-capture"
        handler = _Handler()

        class InterruptedResponse:
            status = 200
            headers = {"Content-Type": "text/event-stream"}
            def __enter__(self): return self
            def __exit__(self, *_args): pass
            def __iter__(self):
                yield b'data: {"id":"stream-req-9","model":"deepseek-flash","choices":[{"delta":{"reasoning_content":"private thought","content":"visible"}}]}\n\n'
                raise TimeoutError("private transport detail")

        with patch.dict("os.environ", {"ZHIJUAN_RAW_API_DIR": str(capture_dir)}), \
                patch("tools.live_budget_stream.urllib.request.urlopen", return_value=InterruptedResponse()):
            serve_stream(handler, self.proxy, self.request)
        self.assertEqual(self.row(), ("UNKNOWN", 200, None, None, None, "stream-req-9",
                                      "stream_transport_error", "TimeoutError"))
        captured = (capture_dir / "responses.ndjson").read_text()
        self.assertNotIn("private thought", captured)
        self.assertNotIn("private transport detail", captured)
        self.assertNotIn("visible", captured)
        self.assertIn(b"provider_stream_incomplete", handler.output.getvalue())

    def test_network_timeout_stays_unknown_without_retry_or_fake_usage(self):
        handler = _Handler()
        with patch("tools.live_budget_stream.urllib.request.urlopen", side_effect=TimeoutError("private timeout")) as send:
            serve_stream(handler, self.proxy, self.request)
        send.assert_called_once()
        self.assertEqual(self.row(), ("UNKNOWN", None, None, None, None, None,
                                      "stream_transport_error", "TimeoutError"))
        self.assertEqual(self.counts(), (1, 1))
        self.assertIn(b"upstream_result_unknown", handler.response[1])

    def test_completed_invalid_json_keeps_known_usage_without_retry(self):
        handler = _Handler()

        class CompletedInvalidResponse:
            status = 200
            headers = {"Content-Type": "text/event-stream"}
            def __enter__(self): return self
            def __exit__(self, *_args): pass
            def __iter__(self):
                yield b'data: {"id":"invalid-req-1","model":"deepseek-flash","choices":[{"delta":{"tool_calls":[{"index":0,"function":{"name":"return_exam_json","arguments":"{\\\"x\\\":1}}"}}]}}]}\n'
                yield b'data: {"id":"invalid-req-1","model":"deepseek-flash","choices":[{"delta":{},"finish_reason":"tool_calls"}],"usage":{"prompt_tokens":12,"completion_tokens":8,"total_tokens":20}}\n'
                yield b'data: [DONE]\n'

        with patch("tools.live_budget_stream.urllib.request.urlopen", return_value=CompletedInvalidResponse()) as send:
            serve_stream(handler, self.proxy, self.request)
        send.assert_called_once()
        with closing(self.ledger.connect()) as db:
            row = db.execute("SELECT status,prompt_tokens,completion_tokens,total_tokens,provider_request_id,finish_reason,content_json_valid,provider_error_code FROM reservations ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(row, ("INVALID_OUTPUT", 12, 8, 20, "invalid-req-1", "tool_calls", 0, "invalid_output"))
        self.assertNotIn(b'{"x":1}', handler.output.getvalue())
        self.assertIn(b'"choices": []', handler.output.getvalue())
        self.assertIn(b'"total_tokens": 20', handler.output.getvalue())
        self.assertEqual(self.counts(), (1, 1))

    def test_finish_length_with_usage_is_known_truncation_not_unknown(self):
        handler = _Handler()

        class CompletedTruncatedResponse:
            status = 200
            headers = {"Content-Type": "text/event-stream"}
            def __enter__(self): return self
            def __exit__(self, *_args): pass
            def __iter__(self):
                yield b'data: {"id":"truncated-req-1","model":"deepseek-flash","choices":[{"delta":{"tool_calls":[{"index":0,"function":{"name":"return_exam_json","arguments":"{\\\"nodes\\\":["}}]},"finish_reason":"length"}],"usage":{"prompt_tokens":12,"completion_tokens":4096,"total_tokens":4108}}\n'
                yield b'data: [DONE]\n'

        with patch("tools.live_budget_stream.urllib.request.urlopen", return_value=CompletedTruncatedResponse()) as send:
            serve_stream(handler, self.proxy, self.request)
        send.assert_called_once()
        with closing(self.ledger.connect()) as db:
            row = db.execute("SELECT status,prompt_tokens,completion_tokens,total_tokens,provider_request_id,finish_reason,content_json_valid,provider_error_code FROM reservations ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(row, ("TRUNCATED_OUTPUT", 12, 4096, 4108, "truncated-req-1", "length", None, "output_truncated"))
        self.assertIn(b"provider_output_truncated", handler.output.getvalue())
        self.assertNotIn(b'nodes', handler.output.getvalue())
        self.assertIn(b'"total_tokens": 4108', handler.output.getvalue())
        self.assertEqual(self.counts(), (1, 1))
