"""Offline business-adapter check for the GPT Runs route."""
import json
import unittest
from unittest.mock import patch

import httpx

from reference_code.adapter_contract import RunRequest
from services.hermes_adapter.http_adapter import HermesHttpAdapter


class GptBusinessRunContractTests(unittest.TestCase):
    def test_business_run_sends_trusted_responses_model_options(self):
        seen = []

        def handler(req):
            seen.append(req)
            if req.method == "POST":
                return httpx.Response(202, json={"run_id": "run_test"})
            return httpx.Response(200, json={"run_id": "run_test", "status": "failed",
                                             "completed": False, "partial": False})

        adapter = HermesHttpAdapter("http://hermes.local", "gateway-key",
                                    httpx.Client(transport=httpx.MockTransport(handler)), 0)
        request = RunRequest("t1", "custom:totokens", "gpt-5.6-sol", "workbench_command",
            {"skill_instructions": "Use only supplied data.", "input": {}},
            "workbench_command_v1", "h", "p", 1, "", "isolated-local-workbench-command-no-tools")
        with patch.dict("os.environ", {"ZHIJUAN_GPT_MODEL_ID": "gpt-5.6-sol"}):
            result = adapter.run_stage(request)
        body = json.loads(seen[0].content)
        self.assertEqual(result.status, "FAILED")
        self.assertEqual((body["provider"], body["model"]), ("custom:totokens", "gpt-5.6-sol"))
        self.assertEqual(body["model_options"], {"reasoning_effort": "xhigh"})


if __name__ == "__main__":
    unittest.main()
