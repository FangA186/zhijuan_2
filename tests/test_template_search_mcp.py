import os
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from services.template_search import mcp_http, tools as tool_module


class TemplateSearchMCPTests(unittest.TestCase):
    def test_tool_schema_has_no_run_credentials_or_job_selector(self):
        self.assertEqual({tool["name"] for tool in tool_module.TOOLS}, {"web_search", "web_read"})
        properties = [tool["inputSchema"]["properties"] for tool in tool_module.TOOLS]
        self.assertEqual(properties[0], {"query": {"type": "string", "maxLength": 600}})
        self.assertEqual(properties[1], {"url": {"type": "string", "maxLength": 8192}})
        self.assertTrue(all(schema["inputSchema"]["additionalProperties"] is False for schema in tool_module.TOOLS))

    def test_fixed_job_binding_is_taken_from_trusted_process_environment(self):
        job_id = str(uuid4())
        with patch.dict(os.environ, {"ZHIJUAN_TEMPLATE_SEARCH_JOB_ID": job_id}), \
                patch.object(tool_module, "TemplateSearchJobRepository", return_value=MagicMock()), \
                patch.object(tool_module, "TemplateRepository", return_value=MagicMock()), \
                patch.object(tool_module, "TemplateRecords", return_value=MagicMock()), \
                patch.object(tool_module, "search_bound_job", return_value={"success": True}) as search:
            service = tool_module.TemplateSearchTools()
            service.call("web_search", {"query": "期末数学试卷"})
        self.assertEqual(search.call_args.args[1], job_id)
        self.assertEqual(search.call_args.args[2], "期末数学试卷")

    def test_delayed_call_keeps_the_old_process_job_after_new_job_starts(self):
        job_a, job_b = str(uuid4()), str(uuid4())
        with patch.dict(os.environ, {"ZHIJUAN_TEMPLATE_SEARCH_JOB_ID": job_a}), \
                patch.object(tool_module, "TemplateSearchJobRepository", return_value=MagicMock()), \
                patch.object(tool_module, "TemplateRepository", return_value=MagicMock()), \
                patch.object(tool_module, "TemplateRecords", return_value=MagicMock()), \
                patch.object(tool_module, "search_bound_job", return_value={"success": True}) as search:
            queued_from_a = tool_module.TemplateSearchTools()
            os.environ["ZHIJUAN_TEMPLATE_SEARCH_JOB_ID"] = job_b
            queued_from_a.call("web_search", {"query": "延迟到达的旧检索"})
        self.assertEqual(search.call_args.args[1], job_a)
        self.assertNotEqual(search.call_args.args[1], job_b)

    def test_http_transport_requires_the_private_per_job_token(self):
        client = TestClient(mcp_http.app)
        response = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        self.assertEqual(response.status_code, 401)

    def test_http_tool_call_does_not_accept_model_supplied_job_id(self):
        client = TestClient(mcp_http.app)
        call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "web_search", "arguments": {"query": "数学期末试卷", "job_id": str(uuid4())}}}
        job_id = str(uuid4())
        with patch.dict(os.environ, {"ZHIJUAN_TEMPLATE_MCP_TOKEN": "t" * 40,
                                     "ZHIJUAN_TEMPLATE_SEARCH_JOB_ID": job_id}), \
                patch.object(tool_module, "TemplateSearchJobRepository", return_value=MagicMock()), \
                patch.object(tool_module, "TemplateRepository", return_value=MagicMock()), \
                patch.object(tool_module, "TemplateRecords", return_value=MagicMock()):
            response = client.post("/mcp", json=call, headers={"Authorization": f"Bearer {'t' * 40}"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["result"]["isError"])

    def test_tool_errors_do_not_disclose_trusted_service_exception_details(self):
        with patch.object(tool_module, "TemplateSearchTools", side_effect=RuntimeError("dsn-secret-value")):
            result = mcp_http._dispatch({"method": "tools/call", "params": {"name": "web_search",
                "arguments": {"query": "数学期末卷"}}})
        self.assertTrue(result["isError"])
        self.assertNotIn("dsn-secret-value", result["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
