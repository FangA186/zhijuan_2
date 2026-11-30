from tests.pg_ledger_fixture import new_ledger, provision_ledger, ledger_bytes, columns as pg_columns
"""Parser receipts bind usage only to a server-issued task reference."""
from tests.live_budget_proxy_shared import *


class BudgetReceiptProxyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = new_ledger()
        provision_ledger(self.ledger)
        self.calls = []
        self.proxy = BudgetProxy(self.ledger, "internal-secret", "provider-secret",
            lambda payload, key: (200, json.dumps({"id": "req-1", "model": "deepseek-v4-pro",
                "usage": {"prompt_tokens": 7, "completion_tokens": 9, "total_tokens": 16},
                "choices": [{"message": {"content": "private payload"}}]}).encode()))

    def process(self, payload):
        return self.proxy.process("/v1/chat/completions", "Bearer internal-secret", payload)

    def count(self):
        with closing(self.ledger.connect()) as db:
            return db.execute("SELECT calls FROM budget WHERE name=%s", (RUN_NAME,)).fetchone()[0]

    def test_exact_parser_receipt_returns_tokens_without_response_body(self):
        payload = body(model="deepseek-v4-pro", messages=[
            {"role": "system", "content": "Role: template_parser."},
            {"role": "user", "content": "synthetic compact map"}])
        marker = json.loads(payload)["messages"][0]["content"].split("Run-Ref: ")[-1]
        self.assertEqual(self.process(payload)[0], 200)
        status, result = self.proxy.receipt("Bearer internal-secret", marker)
        self.assertEqual(status, 200)
        receipt = json.loads(result)
        self.assertEqual(receipt["usage"], {"prompt_tokens": 7, "completion_tokens": 9, "total_tokens": 16})
        self.assertEqual(receipt["task_ref"], marker)
        self.assertEqual(receipt["model"], "deepseek-v4-pro")
        self.assertNotIn(b"private payload", result)

    def test_parser_run_ref_missing_is_rejected_without_reservation(self):
        payload = json.dumps({"model": "deepseek-v4-pro", "messages": [
            {"role": "system", "content": "Role: template_parser."},
            {"role": "user", "content": "synthetic"}]}).encode()
        self.assertEqual(self.process(payload)[0], 400)
        self.assertEqual(self.count(), 0)
        self.assertFalse(self.calls)

    def test_parser_invalid_output_is_recorded_once_with_known_usage(self):
        payload = body(model="deepseek-v4-pro", messages=[
            {"role": "system", "content": "Role: template_parser."},
            {"role": "user", "content": "synthetic compact map"}])
        marker = json.loads(payload)["messages"][0]["content"].split("Run-Ref: ")[-1]
        calls = []
        self.proxy.forward = lambda *_: (calls.append(True) or 200, json.dumps({
            "id": "req-invalid", "model": "deepseek-v4-pro",
            "usage": {"prompt_tokens": 4, "completion_tokens": 3, "total_tokens": 7},
            "_json_contract_error": "INVALID_ARGUMENT_JSON"}).encode())
        status, _ = self.process(payload)
        self.assertEqual(status, 502)
        self.assertEqual(calls, [True])
        self.assertEqual(self.count(), 1)
        receipt_status, raw = self.proxy.receipt("Bearer internal-secret", marker)
        self.assertEqual(receipt_status, 200)
        receipt = json.loads(raw)
        self.assertEqual(receipt["status"], "INVALID_OUTPUT")
        self.assertEqual(receipt["usage"]["total_tokens"], 7)
