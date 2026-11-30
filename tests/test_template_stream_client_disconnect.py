"""A disconnected Hermes client cannot erase a complete provider receipt."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from tests.live_budget_proxy_shared import BudgetProxy, RUN_NAME, body, provision_ledger
from tools.live_budget_stream import serve_stream


class BrokenPipeOutput:
    def write(self, _data):
        raise BrokenPipeError("synthetic closed consumer")
    def flush(self):
        pass


class Handler:
    path = "/v1/chat/completions"
    headers = {"Authorization": "Bearer internal-token"}
    wfile = BrokenPipeOutput()
    def _send_json(self, *_args):
        raise AssertionError("provider stream should have started")
    def send_response(self, _status): pass
    def send_header(self, *_args): pass
    def end_headers(self): pass


class StreamClientDisconnectTests(unittest.TestCase):
    def test_complete_valid_provider_stream_is_succeeded_after_client_broken_pipe(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "budget.sqlite"
            provision_ledger(ledger)
            proxy = BudgetProxy(ledger, "internal-token", "provider-key")
            request = body(stream=True, model="deepseek-v4-pro", messages=[
                {"role": "system", "content": "Role: template_parser."},
                {"role": "user", "content": "synthetic mapping"}])
            class CompleteResponse:
                status = 200
                headers = {"Content-Type": "text/event-stream"}
                def __enter__(self): return self
                def __exit__(self, *_args): pass
                def __iter__(self):
                    yield b'data: {"id":"req-safe","model":"deepseek-v4-pro","choices":[{"delta":{"tool_calls":[{"index":0,"function":{"name":"return_exam_json","arguments":"{}"}}]}}]}\n'
                    yield b'data: {"id":"req-safe","model":"deepseek-v4-pro","choices":[{"delta":{},"finish_reason":"tool_calls"}],"usage":{"prompt_tokens":3959,"completion_tokens":1349,"total_tokens":5308}}\n'
                    yield b'data: [DONE]\n'

            with patch("tools.live_budget_stream.urllib.request.urlopen", return_value=CompleteResponse()):
                serve_stream(Handler(), proxy, request)
            with closing(sqlite3.connect(ledger)) as db:
                row = db.execute("SELECT status,http_status,prompt_tokens,completion_tokens,total_tokens,"
                    "finish_reason,content_json_valid,provider_request_id FROM reservations").fetchone()
                calls = db.execute("SELECT calls FROM budget WHERE name=?", (RUN_NAME,)).fetchone()[0]
            self.assertEqual(row, ("SUCCEEDED", 200, 3959, 1349, 5308,
                "tool_calls", 1, "req-safe"))
            self.assertEqual(calls, 1)

    def test_disconnect_without_provider_done_remains_unknown(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = Path(directory) / "budget.sqlite"
            provision_ledger(ledger)
            proxy = BudgetProxy(ledger, "internal-token", "provider-key")
            request = body(stream=True, messages=[
                {"role": "system", "content": "Role: author."},
                {"role": "user", "content": "synthetic"}])

            class MissingDoneResponse:
                status = 200
                headers = {"Content-Type": "text/event-stream"}
                def __enter__(self): return self
                def __exit__(self, *_args): pass
                def __iter__(self):
                    yield b'data: {"id":"req-safe","model":"deepseek-flash","choices":[{"delta":{"content":"{}"}}]}\n'
                    yield b'data: {"id":"req-safe","model":"deepseek-flash","choices":[{"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":2,"completion_tokens":1,"total_tokens":3}}\n'

            with patch("tools.live_budget_stream.urllib.request.urlopen", return_value=MissingDoneResponse()):
                serve_stream(Handler(), proxy, request)
            with closing(sqlite3.connect(ledger)) as db:
                row = db.execute("SELECT status,prompt_tokens,completion_tokens,total_tokens,"
                    "content_json_valid,finish_reason FROM reservations").fetchone()
            self.assertEqual(row, ("UNKNOWN", 2, 1, 3, 1, "stop"))


if __name__ == "__main__":
    unittest.main()
