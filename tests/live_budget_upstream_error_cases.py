from tests.pg_ledger_fixture import new_ledger, provision_ledger, ledger_bytes, columns as pg_columns
"""Non-stream provider HTTPError handling through the real budget proxy."""
import io
import json
import tempfile
import urllib.error
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from tests.live_budget_proxy_shared import *


class BudgetUpstreamHttpErrorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ledger = new_ledger()
        provision_ledger(self.ledger)
        self.proxy = BudgetProxy(self.ledger, "internal-token", "provider-key")

    def provider_error(self, status):
        raw = json.dumps({"error": {"type": "invalid_request_error", "code": "bad_schema",
            "message": "private provider body must not be logged"}}).encode()
        headers = {"Content-Type": "application/json", "x-ds-trace-id": f"trace-{status}"}
        return urllib.error.HTTPError("https://provider.invalid", status, "rejected", headers, io.BytesIO(raw))

    def reservation(self):
        with closing(self.ledger.connect()) as db:
            return db.execute("""SELECT status, http_status, prompt_tokens, completion_tokens,
                total_tokens, provider_request_id, provider_error_code, provider_error_type
                FROM reservations ORDER BY id DESC LIMIT 1""").fetchone()

    def counts(self):
        with closing(self.ledger.connect()) as db:
            return db.execute("SELECT calls, reserved_cny FROM budget WHERE name=%s", (RUN_NAME,)).fetchone()

    def test_nonstream_4xx_is_known_and_408_5xx_remain_unknown(self):
        for status in (400, 429, 408, 500):
            with self.subTest(status=status):
                capture_dir = self.root / f"capture-{status}"
                expected_status = "UPSTREAM_ERROR" if status in (400, 429) else "UNKNOWN"
                expected_error = "upstream_rejected" if expected_status == "UPSTREAM_ERROR" else "upstream_result_unknown"
                with patch.dict("os.environ", {"ZHIJUAN_RAW_API_DIR": str(capture_dir)}), \
                        patch("tools.live_budget_upstream.urllib.request.urlopen",
                              side_effect=self.provider_error(status)) as send:
                    result, payload = self.proxy.process(
                        "/v1/chat/completions", "Bearer internal-token", body())
                send.assert_called_once()
                self.assertEqual(result, 502)
                self.assertIn(expected_error.encode(), payload)
                self.assertNotIn(b"private provider body", payload)
                self.assertEqual(self.reservation(), (expected_status, status, None, None, None,
                    f"trace-{status}", "bad_schema", "invalid_request_error"))
                captured = (capture_dir / "responses.ndjson").read_text()
                self.assertIn(f"trace-{status}", captured)
                self.assertNotIn("private provider body", captured)
        self.assertEqual(self.counts(), (4, 4))
        self.assertNotIn(b"private provider body", ledger_bytes(self.ledger))
