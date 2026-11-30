"""Hermes instructions carry only the server-created parser task reference."""
import json
import unittest

import httpx

from reference_code.adapter_contract import RunRequest
from services.hermes_adapter.http_adapter import HermesHttpAdapter


class HermesParserRunRefTests(unittest.TestCase):
    def _run(self, role, model, task_ref):
        requests = []

        def handler(req):
            requests.append(req)
            if req.method == "POST":
                return httpx.Response(202, json={"run_id": "run_test"})
            return httpx.Response(200, json={"run_id": "run_test", "status": "failed",
                "completed": False, "partial": True})

        client = httpx.Client(transport=httpx.MockTransport(handler))
        adapter = HermesHttpAdapter("http://hermes.local", "gateway", client, 0)
        request = RunRequest(task_ref, "deepseek", model, role, {"input": {}},
            "template_parse_map_v1", "", "", 1, "", "isolated-parser")
        adapter.run_stage(request)
        client.close()
        return json.loads(requests[0].content)

    def test_parser_run_ref_and_pro_model_reach_hermes_system_instructions(self):
        body = self._run("template_parser", "deepseek-v4-pro", "template-parser-job-0")
        self.assertEqual(body["model"], "deepseek-v4-pro")
        self.assertIn("Role: template_parser.", body["instructions"])
        self.assertEqual(body["instructions"].count("Run-Ref:"), 1)
        self.assertIn("\nRun-Ref: template-parser-job-0\n", body["instructions"])

    def test_other_roles_receive_no_run_ref_marker(self):
        body = self._run("author", "deepseek-flash", "author-task")
        self.assertNotIn("Run-Ref:", body["instructions"])


if __name__ == "__main__":
    unittest.main()
