from tests.pg_ledger_fixture import new_ledger, provision_ledger, ledger_bytes, columns as pg_columns
"""Budget-proxy strict-schema readiness and pre-reservation tests."""
from tests.live_budget_proxy_shared import *
from tools.deepseek_json_contract import FUNCTION_NAME
from tools.live_budget_status import strict_schemas_ready
from tools.live_budget_stream import serve_stream


class BudgetPreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = new_ledger()
        provision_ledger(self.ledger)
        self.proxy = BudgetProxy(self.ledger, "internal-secret", "provider-secret")

    def count(self):
        with closing(self.ledger.connect()) as db:
            return db.execute("SELECT calls FROM budget WHERE name=%s", (RUN_NAME,)).fetchone()[0]

    def process(self, payload=None):
        return self.proxy.process("/v1/chat/completions", "Bearer internal-secret", payload or body())

    def test_missing_role_schema_fails_before_reservation(self):
        for role in ("planner", "author", "reviewer", "solver"):
            with self.subTest(role=role):
                messages = ([{"role": "system", "content": f"Role: {role}."}]
                            if role != "solver" else [{"role": "user", "content": "Solve."}])
                request = body(messages=messages)
                with patch("tools.deepseek_json_contract.output_schema", side_effect=FileNotFoundError):
                    status, response = self.process(request)
                self.assertEqual(status, 503)
                self.assertIn(b"strict_schema_unavailable", response)
                self.assertEqual(self.count(), 0)

    def test_schema_is_built_before_charged_forward(self):
        import tools.live_budget_proxy as module
        prepare, order = module.prepare_strict_request, []

        def preflight(value):
            order.append(("schema", self.count()))
            return prepare(value)

        def forward(payload, key):
            order.append(("forward", self.count()))
            return 200, b"{}"

        self.proxy.forward = forward
        with patch("tools.live_budget_proxy.prepare_strict_request", side_effect=preflight):
            self.assertEqual(self.process()[0], 200)
        self.assertEqual(order, [("schema", 0), ("forward", 1)])

    def test_upstream_forward_does_not_reload_schema_after_reserve(self):
        import tools.live_budget_proxy as proxy_module
        response = {"id": "fixture", "model": "deepseek-flash", "usage": {"total_tokens": 1},
                    "choices": [{"finish_reason": "tool_calls", "message": {"tool_calls": [{
                        "function": {"name": FUNCTION_NAME, "arguments": '{"result":"ok"}'}}]}}]}

        class Reply:
            status, headers = 200, {"Content-Type": "application/json"}
            def __enter__(self): return self
            def __exit__(self, *_args): pass
            def read(self): return json.dumps(response).encode()

        prepare = proxy_module.prepare_strict_request
        with patch("tools.live_budget_proxy.prepare_strict_request", wraps=prepare) as strict, \
                patch("tools.live_budget_upstream.urllib.request.urlopen", return_value=Reply()):
            self.assertEqual(self.process()[0], 200)
        self.assertEqual(strict.call_count, 1)
        self.assertEqual(self.count(), 1)

    def test_stream_schema_failure_is_pre_reservation(self):
        class Handler:
            path = "/v1/chat/completions"
            headers = {"Authorization": "Bearer internal-secret"}
            response = None
            def _send_json(self, status, payload): self.response = status, payload

        handler = Handler()
        request = body(stream=True, messages=[{"role": "system", "content": "Role: reviewer."}])
        with patch("tools.live_budget_proxy.prepare_strict_request", side_effect=FileNotFoundError), \
                patch("tools.live_budget_stream.reserve") as reserve_call:
            serve_stream(handler, self.proxy, request)
        self.assertEqual(handler.response[0], 503)
        self.assertIn(b"strict_schema_unavailable", handler.response[1])
        reserve_call.assert_not_called()
        self.assertEqual(self.count(), 0)

    def test_models_readiness_fails_closed_when_strict_schemas_are_missing(self):
        with patch("tools.live_budget_status.strict_schemas_ready", return_value=False):
            status, response = self.proxy.models("/v1/models", "Bearer internal-secret")
        self.assertEqual(status, 503)
        self.assertIn(b"strict_schema_unavailable", response)
        self.assertEqual(self.count(), 0)

    def test_each_role_schema_is_required_for_readiness(self):
        required = ("candidate.schema.json", "blueprint-design.schema.json", "question-review.schema.json")
        for missing in required:
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for filename in required:
                    if filename != missing:
                        (root / filename).write_text('{"type":"object"}', encoding="utf-8")
                self.assertFalse(strict_schemas_ready(root))


class BudgetStatusReadinessTests(unittest.TestCase):
    def test_local_role_schemas_are_ready(self):
        self.assertTrue(strict_schemas_ready())
