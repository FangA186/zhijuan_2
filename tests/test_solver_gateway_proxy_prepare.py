"""Fake gateway-to-proxy contract check for the isolated solver profile."""
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from services.hermes_adapter.isolation_gateway import Handler
from tools.live_budget_proxy import BudgetProxy
from tools.live_budget_responses import declared_role


class Reply:
    status = 200

    def __enter__(self): return self
    def __exit__(self, *_args): return None
    def read(self, *_args): return b'{"run_id":"run_fake"}'


class FakeHandler:
    path = "/v1/runs"

    def __init__(self, payload):
        self.headers = {"Authorization": "Bearer solver-client", "Content-Length": str(len(payload))}
        self.rfile = io.BytesIO(payload)
        self.wfile = io.BytesIO()
        self.status = None

    def send_error(self, status): self.status = status
    def send_response(self, status): self.status = status
    def send_header(self, *_args): pass
    def end_headers(self): pass


class SolverGatewayProxyTests(unittest.TestCase):
    def test_rebuilt_role_marker_survives_proxy_preflight(self):
        question = {"local_id": "q1", "kind": "short_answer",
            "prompt": [{"type": "text", "text": "Solve."}], "options": [], "score_x100": 100,
            "material_ids": [], "children": [], "answer_space_lines": 1}
        run_body = {"provider": "custom:totokens", "model": "gpt-5.6-sol",
            "model_options": {"reasoning_effort": "xhigh"},
            "instructions": "Role: solver. Use only this public question.",
            "input": json.dumps({"public_question": question})}
        seen = {}

        def forward(request, timeout):
            payload = json.loads(request.data)
            # Hermes Responses transport converts Runs model options into Responses fields.
            responses = {"model": payload["model"], "instructions": payload["instructions"],
                "input": payload["input"], "reasoning": {"effort": "xhigh"}, "store": False}
            proxy = BudgetProxy(Path("/unused"), "local-proxy", "fixture-key")
            status, prepared = proxy.prepare("/v1/responses", "Bearer local-proxy",
                                            json.dumps(responses).encode())
            seen.update(status=status, body=json.loads(prepared) if status == 200 else {})
            return Reply()

        fake = FakeHandler(json.dumps(run_body).encode())
        with patch.dict("os.environ", {
                "HERMES_SOLVER_API_KEY": "solver-client",
                "HERMES_SOLVER_UPSTREAM_KEY": "hermes-upstream",
                "HERMES_SOLVER_UPSTREAM_URL": "http://hermes.local",
                "HERMES_SOLVER_MODEL_ID": "gpt-5.6-sol",
                "ZHIJUAN_GPT_MODEL_ID": "gpt-5.6-sol"}), \
             patch("services.hermes_adapter.isolation_gateway.urlopen", side_effect=forward), \
             patch("builtins.open", unittest.mock.mock_open(read_data="Solver skill has no role marker.")):
            Handler._forward(fake, "POST")

        self.assertEqual(fake.status, 200)
        self.assertEqual(seen["status"], 200)
        self.assertEqual(declared_role(seen["body"]), "solver")
        self.assertIn("Role: solver.", seen["body"]["instructions"])


if __name__ == "__main__":
    unittest.main()
