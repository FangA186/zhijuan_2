"""HTTP request handlers for the local GPT Responses budget proxy."""
from __future__ import annotations

import json
import urllib.parse
from http.server import BaseHTTPRequestHandler

try:
    from tools.live_budget_ledger import MAX_BODY_BYTES
except ModuleNotFoundError:
    from live_budget_ledger import MAX_BODY_BYTES


def handler_for(proxy):
    class Handler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            auth = self.headers.get("Authorization", "")
            if parsed.path == "/internal/receipts":
                params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
                refs = params.get("task_ref", [])
                if len(params) != 1 or len(refs) != 1:
                    self._send_json(400, b'{"error":"invalid_task_ref"}')
                else:
                    self._send_json(*proxy.receipt(auth, refs[0]))
            elif parsed.path == "/internal/dispatch-evidence":
                params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
                refs, sinces = params.get("task_ref", []), params.get("since", [])
                if len(params) > 2 or len(refs) != 1 or len(sinces) > 1:
                    self._send_json(400, b'{"error":"invalid_query"}')
                else:
                    self._send_json(*proxy.dispatch_evidence(auth, refs[0], sinces[0] if sinces else None))
            elif parsed.path == "/internal/negative-admissions":
                params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
                refs, limits = params.get("task_ref", []), params.get("limit", [])
                if len(params) > 2 or len(refs) > 1 or len(limits) > 1:
                    self._send_json(400, b'{"error":"invalid_query"}')
                else:
                    self._send_json(*proxy.negative_admissions(
                        auth, refs[0] if refs else None, limits[0] if limits else None))
            elif parsed.path == "/internal/budget":
                params = urllib.parse.parse_qs(parsed.query)
                flat = {key: values[0] for key, values in params.items()}
                self._send_json(*proxy.budget_status(auth, flat))
            else:
                self._send_json(*proxy.models(self.path, auth))

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", "-1"))
            except ValueError:
                length = -1
            if length < 0 or length > MAX_BODY_BYTES:
                self._send_json(413, b'{"error":"body_too_large"}')
                return
            raw = self.rfile.read(length)
            try:
                streaming = json.loads(raw).get("stream") is True
            except (ValueError, AttributeError):
                streaming = False
            if streaming:
                if __package__:
                    from tools.live_budget_stream import serve_stream
                else:
                    from live_budget_stream import serve_stream
                serve_stream(self, proxy, raw)
                return
            status, payload = proxy.process(self.path, self.headers.get("Authorization", ""), raw)
            self._send_json(status, payload)

        def log_message(self, format, *args):
            pass  # Access logs can contain request paths or credentials.

    return Handler
