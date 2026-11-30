"""Fake-only EOF and terminal behavior for the Responses relay."""
import io
import json
import unittest
from unittest.mock import patch

from tools.live_budget_stream import serve_stream


class _Handler:
    path = "/v1/responses"
    headers = {"Authorization": "Bearer internal"}

    def __init__(self):
        self.wfile = io.BytesIO()

    def send_response(self, _status): pass
    def send_header(self, *_args): pass
    def end_headers(self): pass
    def _send_json(self, *_args): raise AssertionError("fake stream should be accepted")


class _Proxy:
    ledger = object()
    upstream_key = "fake-key"

    @staticmethod
    def mark_dispatch(_body):
        pass  # This transport-only fixture mocks the durable admission boundary.

    @staticmethod
    def prepare(*_args):
        return 200, json.dumps({"model": "gpt-5.6-sol", "instructions": "Role: template_structure_parser.\nRun-Ref: workbench-structure-j1"}).encode()


class _Response:
    status = 200
    headers = {"Content-Type": "text/event-stream"}
    def __init__(self, lines):
        self.lines = lines

    def __enter__(self): return self
    def __exit__(self, *_args): pass
    def __iter__(self): return iter(self.lines)


def _event(event_type, response=None, **fields):
    payload = {"type": event_type, **fields}
    if response is not None:
        payload["response"] = response
    return b"data: " + json.dumps(payload).encode()


class ResponsesEofTests(unittest.TestCase):
    def invoke(self, lines):
        handler = _Handler()
        with patch("tools.live_budget_stream.reserve", return_value=17), \
                patch("tools.live_budget_stream.bind_receipt"), \
                patch("tools.live_budget_stream.record_result") as record, \
                patch("tools.live_budget_stream.urllib.request.urlopen", return_value=_Response(lines)):
            serve_stream(handler, _Proxy(), b"{}")
        return handler.wfile.getvalue(), record

    def test_unterminated_final_frame_is_forwarded_as_a_complete_sse_event(self):
        terminal = _event("response.completed", {"id": "resp-1", "model": "gpt-5.6-sol",
            "status": "completed", "usage": {"input_tokens": 2, "output_tokens": 3, "total_tokens": 5}})
        content, record = self.invoke([terminal])
        self.assertTrue(content.endswith(b"\n\n"))
        self.assertIn(b'"type": "response.completed"', content)
        self.assertEqual(record.call_args.args[2:4], ("SUCCEEDED", 200))

    def test_partial_delta_without_terminal_stays_unknown(self):
        delta = _event("response.output_text.delta", delta="partial JSON")
        content, record = self.invoke([delta])
        self.assertTrue(content.endswith(b"\n\n"))
        self.assertEqual(record.call_args.args[2:4], ("UNKNOWN", 200))

    def test_done_after_completed_ends_the_stream_without_changing_success(self):
        terminal = _event("response.completed", {"id": "resp-2", "model": "gpt-5.6-sol",
            "status": "completed", "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}})

        class StopsAfterDone(_Response):
            def __iter__(self):
                yield terminal + b"\n"
                yield b"\n"
                yield b"data: [DONE]\n"
                yield b"\n"
                raise AssertionError("relay read beyond the Responses done marker")

        handler = _Handler()
        with patch("tools.live_budget_stream.reserve", return_value=18), \
                patch("tools.live_budget_stream.bind_receipt"), \
                patch("tools.live_budget_stream.record_result") as record, \
                patch("tools.live_budget_stream.urllib.request.urlopen", return_value=StopsAfterDone([])):
            serve_stream(handler, _Proxy(), b"{}")
        self.assertEqual(record.call_args.args[2:4], ("SUCCEEDED", 200))
        self.assertIn(b"data: [DONE]\n\n", handler.wfile.getvalue())


if __name__ == "__main__":
    unittest.main()
