from tests.pg_ledger_fixture import new_ledger, provision_ledger, ledger_bytes, columns as pg_columns
"""Template parser uses a trusted output cap and bounded upstream timeout."""
import io
import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from tests.live_budget_proxy_shared import BudgetProxy, RUN_NAME, body, provision_ledger
from tools.live_budget_stream import serve_stream


class Handler:
    path = "/v1/chat/completions"

    def __init__(self):
        self.headers = {"Authorization": "Bearer internal-token"}
        self.output = io.BytesIO()
        self.wfile = self.output
        self.response = None

    def _send_json(self, status, payload): self.response = (status, payload)
    def send_response(self, status): self.response_status = status
    def send_header(self, *_args): pass
    def end_headers(self): pass


class ParserOutputCapTests(unittest.TestCase):
    def test_parser_cap_is_role_bound_and_timeout_is_360_seconds(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = new_ledger()
            provision_ledger(ledger)
            proxy = BudgetProxy(ledger, "internal-token", "provider-key")
            handler = Handler()
            request = body(stream=True, max_tokens=4096, messages=[
                {"role": "system", "content": "Role: template_parser."},
                {"role": "user", "content": "compact source map"}])

            def timeout(req, timeout):
                sent = json.loads(req.data)
                self.assertEqual(sent["max_tokens"], 65536)
                self.assertEqual(sent["thinking"], {"type": "enabled"})
                self.assertEqual(sent["reasoning_effort"], "high")
                self.assertEqual(sent["tool_choice"], "auto")
                self.assertEqual(timeout, 360)
                raise TimeoutError("synthetic timeout")

            with patch("tools.live_budget_stream.urllib.request.urlopen", side_effect=timeout) as send:
                serve_stream(handler, proxy, request)
            send.assert_called_once()
            with closing(ledger.connect()) as db:
                status = db.execute("SELECT status FROM reservations WHERE name=%s", (RUN_NAME,)).fetchone()[0]
            self.assertEqual(status, "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
