import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from reference_code.adapter_contract import RunResult
from services.template_search import hermes_runtime


# Exercise retained isolation rules; search remains disabled outside this explicit test-only override.
@patch('services.template_search.policy.SEARCH_ENABLED', True)
class HermesSearchLeaseTests(unittest.TestCase):
    def test_run_uses_the_job_lease_without_putting_identity_in_model_input(self):
        job_id = str(uuid4())
        lease = MagicMock(hermes_base_url="http://127.0.0.1:1234/p/template_search", api_key="private",
            verified_mcp_tools=sorted(hermes_runtime._SCOPED_TOOLS), verified_builtin_tools=[])
        fake_transport = MagicMock()
        fake_transport.run_stage.return_value = RunResult("SUCCEEDED", {}, (), {}, None)
        with patch.object(hermes_runtime.container_runtime, "start", return_value=lease) as start, \
                patch.object(hermes_runtime, "HermesHttpAdapter", return_value=fake_transport) as adapter:
            runtime = hermes_runtime.HermesTemplateSearchRuntime()
            result = runtime.run({"job_id": job_id, "search_model_id": "deepseek-flash",
                "deadline_utc": "2030-01-01T00:00:00+00:00", "search_context": {"prompt": "x"}},
                lambda _event: None, lambda: False)
        start.assert_called_once_with(job_id)
        adapter.assert_called_once_with(base_url=lease.hermes_base_url, api_key="private")
        request = fake_transport.run_stage.call_args.args[0]
        self.assertEqual(request.role, "template_search")
        self.assertEqual(request.max_iterations, 14)
        self.assertEqual(request.input_payload["input"], {"prompt": "x"})
        self.assertNotIn("job_id", request.input_payload["input"])
        self.assertEqual(result.status, "SUCCEEDED")

    def test_run_fails_closed_when_hermes_manifest_has_extra_tools(self):
        job_id = str(uuid4())
        lease = MagicMock(hermes_base_url="http://127.0.0.1:1234/p/template_search", api_key="private",
            verified_mcp_tools=[*hermes_runtime._SCOPED_TOOLS, "mcp__other__tool"], verified_builtin_tools=[])
        transport = MagicMock()
        with patch.object(hermes_runtime.container_runtime, "start", return_value=lease), \
                patch.object(hermes_runtime, "HermesHttpAdapter", return_value=transport):
            runtime = hermes_runtime.HermesTemplateSearchRuntime()
            with self.assertRaises(RuntimeError):
                runtime.run({"job_id": job_id, "search_model_id": "deepseek-flash",
                    "deadline_utc": "2030-01-01T00:00:00+00:00", "search_context": {}},
                    lambda _event: None, lambda: False)
        transport.run_stage.assert_not_called()

    def test_status_and_stop_reload_only_the_fixed_job_lease(self):
        job_id = str(uuid4())
        lease = MagicMock(hermes_base_url="http://127.0.0.1:1234/p/template_search", api_key="private")
        transport = MagicMock()
        transport._request.return_value.status_code = 200
        transport._request.return_value.json.return_value = {"run_id": "run_abc", "status": "cancelled"}
        with patch.object(hermes_runtime, "load", return_value=lease) as load, \
                patch.object(hermes_runtime, "HermesHttpAdapter", return_value=transport):
            runtime = hermes_runtime.HermesTemplateSearchRuntime()
            self.assertEqual(runtime.get_run(job_id, "run_abc")["status"], "cancelled")
            runtime.stop_job(job_id, "run_abc")
        load.assert_called_with(job_id)
        self.assertEqual(transport._request.call_args_list[0].args[:2], ("GET", "/v1/runs/run_abc"))
        self.assertEqual(transport._request.call_args_list[1].args[:2], ("POST", "/v1/runs/run_abc/stop"))

    def test_readiness_checks_container_prerequisites_without_model_dispatch(self):
        with patch.object(hermes_runtime.container_runtime, "check_available") as check:
            hermes_runtime.HermesTemplateSearchRuntime().require_isolated_profile()
        check.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
