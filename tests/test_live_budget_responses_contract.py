"""Targeted offline checks for the trusted GPT Responses proxy contract."""
import json
import unittest
from unittest.mock import patch

from tools.live_budget_responses import (
    declared_role, model_allowed_for_role, prepare_request, public_response,
    public_stream_event, response_metadata, trusted_run_ref, encode_public_sse_frame,
)
from tools.live_budget_proxy import BudgetProxy
from tools.live_budget_upstream import forward_upstream


class ResponsesContractTests(unittest.TestCase):
    def setUp(self):
        model = patch.dict('os.environ', {'ZHIJUAN_GPT_MODEL_ID': 'gpt-5.6-sol'})
        model.start(); self.addCleanup(model.stop)

    def request(self, **values):
        return {
            "provider": "custom:totokens",
            "model": "gpt-5.6-sol",
            "instructions": "Role: template_parser.\nRun-Ref: parse-123",
            "input": '{"public_question": {}}',
            **values,
        }

    def test_role_and_parser_reference_come_from_instructions(self):
        body = self.request()
        self.assertEqual(declared_role(body), "template_parser")
        self.assertEqual(trusted_run_ref(body), "parse-123")
        self.assertTrue(model_allowed_for_role(body["model"], "template_parser"))

    def test_proxy_rebuilds_model_storage_reasoning_and_schema(self):
        body = self.request(include=["reasoning.encrypted_content"],
                            prompt_cache_key="cache_123", parallel_tool_calls=True, tools=[])
        with patch("tools.live_budget_responses.output_schema", return_value={"type": "object"}):
            prepared = prepare_request(body)
        self.assertEqual(prepared["model"], "gpt-5.6-sol")
        self.assertIs(prepared["store"], False)
        self.assertEqual(prepared["reasoning"], {"effort": "xhigh"})
        self.assertEqual(prepared["text"]["format"]["schema"], {"type": "object"})
        self.assertNotIn("tools", prepared)
        self.assertNotIn("include", prepared)
        self.assertNotIn("prompt_cache_key", prepared)

    def test_tool_capability_and_untrusted_role_are_rejected(self):
        with patch("tools.live_budget_responses.output_schema", return_value={"type": "object"}):
            with self.assertRaises(ValueError):
                prepare_request(self.request(tools=[{"type": "function"}]))
            with self.assertRaises(ValueError):
                prepare_request(self.request(instructions="Role: unknown."))

    def test_response_content_hides_reasoning_and_keeps_usage(self):
        body = {"id": "resp_1", "model": "gpt-5.6-sol",
                "output": [{"type": "reasoning", "summary": "private"},
                           {"type": "message", "content": [{"type": "output_text", "text": "{}"}]}],
                "usage": {"input_tokens": 8, "output_tokens": 2, "total_tokens": 10}}
        public = public_response(body)
        self.assertEqual(len(public["output"]), 1)
        self.assertEqual(response_metadata(body)["usage"],
                         {"prompt_tokens": 8, "completion_tokens": 2, "total_tokens": 10})
        self.assertIsNone(public_stream_event({"type": "response.reasoning_summary_text.delta",
                                               "delta": "private"}))

    def test_stream_frames_remain_delimited_and_done_is_accepted(self):
        diagnostics = {}
        raw = b'data: {"type":"response.completed","response":{"id":"r1","model":"gpt-5.6-sol","usage":{"input_tokens":1,"output_tokens":2,"total_tokens":3},"output":[]}}\n\n'
        frame = encode_public_sse_frame(raw.splitlines(keepends=True), diagnostics)
        self.assertEqual(frame.count(b"\n\n"), 1)
        self.assertEqual(diagnostics["terminal_event"], "response.completed")
        self.assertEqual(encode_public_sse_frame([b"data: [DONE]\n", b"\n"], diagnostics),
                         b"data: [DONE]\n\n")

    def test_invalid_run_reference_is_rejected(self):
        body = self.request(instructions="Role: template_parser.\nRun-Ref: bad value")
        with patch("tools.live_budget_responses.output_schema", return_value={"type": "object"}):
            with self.assertRaises(ValueError):
                prepare_request(body)

    def test_terminal_failure_is_known_and_never_replayed(self):
        calls, settlements = [], []
        def forward(raw, _key):
            calls.append(raw)
            return 200, json.dumps({"id": "r1", "model": "gpt-5.6-sol", "status": "failed",
                "usage": {"input_tokens": 4, "output_tokens": 1, "total_tokens": 5}}).encode()
        proxy = BudgetProxy(None, "internal", "relay", forward=forward)
        body = {"provider": "custom:totokens", "model": "gpt-5.6-sol",
                "instructions": "Role: author.", "input": "{}"}
        with patch("tools.live_budget_responses.output_schema", return_value={"type": "object"}), \
             patch("tools.live_budget_proxy.reserve", return_value=1), \
             patch("tools.live_budget_proxy.bind_receipt"), \
             patch("tools.live_budget_proxy.record_result",
                   side_effect=lambda _ledger, _rid, status, *_args: settlements.append(status)):
            status, _ = proxy.process("/v1/responses", "Bearer internal", json.dumps(body).encode())
        self.assertEqual(status, 200)
        self.assertEqual(settlements, ["UPSTREAM_ERROR"])
        self.assertEqual(len(calls), 1)

    def test_upstream_route_header_and_public_response_are_fixed(self):
        captured = {}
        class Reply:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *_args): pass
            def read(self):
                return json.dumps({"id": "r1", "model": "gpt-5.6-sol",
                    "output": [{"type": "reasoning", "summary": "private"},
                               {"type": "message", "content": []}]}).encode()
        def fake_urlopen(request, timeout):
            captured.update(url=request.full_url, headers=dict(request.header_items()),
                            data=request.data, timeout=timeout)
            return Reply()
        with patch("tools.live_budget_upstream.urllib.request.urlopen", side_effect=fake_urlopen):
            status, response = forward_upstream(b'{"store":false}', "fixture-token")
        self.assertEqual(status, 200)
        self.assertEqual(captured["url"], "https://drc.totokens.cc/responses")
        self.assertEqual(captured["headers"]["X-openai-actor-authorization"], "local-image-extension")
        self.assertTrue(captured["data"].startswith(b'{"store":false}'))
        self.assertEqual(len(json.loads(response)["output"]), 1)


if __name__ == "__main__":
    unittest.main()
