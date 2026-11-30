"""Hermes reconciliation queries a persisted run without starting another."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from reference_code.adapter_contract import RunRequest, RunResult
from services.template_documents import reconciliation
from services.template_documents.runtime import TemplateParserRuntime


class Response:
    status_code = 200

    def json(self):
        mapping = {"schema_version": 1, "template_id": "t1", "document_title": "",
            "duration_minutes": None, "total_score_x100": None, "nodes": [],
            "document_source_ids": [], "answer_sources": [], "unclassified_source_ids": []}
        return {"run_id": "run_existing", "status": "completed", "completed": True,
            "partial": False, "output": json.dumps(mapping),
            "usage": {"input_tokens": 12, "output_tokens": 20, "total_tokens": 32}}


class ReadOnlyTransport:
    def __init__(self): self.calls = []
    def _request(self, method, path):
        self.calls.append((method, path))
        if method != "GET": raise AssertionError("reconciliation must never start or stop a run")
        return Response()
    def get_terminal(self, run_ref, timeout=None):
        self.calls.append(("GET", f"/v1/runs/{run_ref}"))
        return Response().json()


class TemplateReconciliationTests(unittest.TestCase):
    def test_native_failure_without_usage_reads_exact_budget_receipt(self):
        from services.api.settings import settings
        result = RunResult("FAILED", None, (), {}, "HERMES_OUTPUT_TRUNCATED")
        request = RunRequest("template-parser-j1-0", "deepseek", "deepseek-v4-pro",
            "template_parser", {}, "template_parse_map_v1", "", "", 1, "", "isolated-template-parser-no-tools")
        receipt = {"task_ref": request.task_ref, "role": request.role, "model": request.model_id,
            "status": "TRUNCATED_OUTPUT", "usage": {"prompt_tokens": 13,
                "completion_tokens": 21, "total_tokens": 34}}
        response = SimpleNamespace(status_code=200, json=lambda: receipt)
        with patch.object(settings, "budget_internal_url", "http://127.0.0.1:8650/internal/budget"), \
             patch.object(settings, "budget_proxy_token", "internal-token"), \
             patch("services.template_documents.runtime.httpx.get", return_value=response) as get:
            enriched = TemplateParserRuntime._attach_budget_receipt(request, result)
        self.assertEqual(enriched.usage["total_tokens"], 34)
        self.assertEqual(enriched.usage["source"], "budget_proxy")
        self.assertEqual(get.call_args.args[0], "http://127.0.0.1:8650/internal/receipts")
        self.assertEqual(get.call_args.kwargs["params"], {"task_ref": request.task_ref})

    def test_receipt_for_different_model_or_task_is_not_used(self):
        from services.api.settings import settings
        result = RunResult("FAILED", None, (), {}, "HERMES_OUTPUT_TRUNCATED")
        request = RunRequest("template-parser-j1-0", "deepseek", "deepseek-v4-pro",
            "template_parser", {}, "template_parse_map_v1", "", "", 1, "", "isolated-template-parser-no-tools")
        response = SimpleNamespace(status_code=200, json=lambda: {"task_ref": "other",
            "role": request.role, "model": request.model_id, "usage": {"total_tokens": 99}})
        with patch.object(settings, "budget_internal_url", "http://127.0.0.1:8650/internal/budget"), \
             patch.object(settings, "budget_proxy_token", "internal-token"), \
             patch("services.template_documents.runtime.httpx.get", return_value=response):
            enriched = TemplateParserRuntime._attach_budget_receipt(request, result)
        self.assertEqual(enriched.usage, {})

    def test_persisted_run_is_get_only_and_requires_bound_receipt(self):
        transport = ReadOnlyTransport()
        runtime = TemplateParserRuntime(SimpleNamespace(get_terminal=transport.get_terminal))
        request = RunRequest("template-parser-j1-0", "deepseek", "model", "template_parser", {},
            "template_parse_map_v1", "", "", 1, "", "isolated-template-parser-no-tools")
        from services.api.settings import settings
        with patch.object(settings, 'budget_proxy_token', ''):
            result = runtime.reconcile_chunk("j1", 0, "run_existing", request=request, timeout=0.5)
        self.assertEqual(result.status, "UNKNOWN")
        self.assertEqual(result.usage, {})
        self.assertEqual(transport.calls, [("GET", "/v1/runs/run_existing")])

    def test_restart_rebuilds_mapping_request_without_running_it(self):
        runtime = TemplateParserRuntime(SimpleNamespace())
        request = runtime.rebuild_reconcile_request({"job_id": "j1", "template_id": "t1",
            "deadline_utc": "2026-10-10T00:00:00+00:00"}, 0,
            [{"source_id": "s001", "kind": "text", "text": "题干"}])
        self.assertEqual(request.task_ref, "template-parser-j1-0")
        self.assertEqual(request.schema_name, "template_parse_map_v1")
        self.assertEqual(request.input_payload["input"]["source_segments"][0]["source_id"], "s001")
        self.assertFalse(hasattr(runtime.adapter, "run_stage"))

    def test_scheduler_scans_only_persisted_reconciling_template_jobs(self):
        class Jobs:
            def __init__(self): self.jobs = self
            def reconciling_for_poll(self, limit):
                self.limit = limit
                return [{"job_id": "j1", "hermes_run_id": "run_existing"}]
        jobs = Jobs()
        with patch.object(reconciliation, "ParseJobRepository", return_value=jobs), \
             patch.object(reconciliation, "reconcile_template_parse_job") as poll:
            self.assertEqual(reconciliation.reconcile_pending_template_parse_jobs(), 1)
        poll.assert_called_once_with("j1", job_repository=jobs.jobs,
            timeout=5.0, force=False)

    def test_existing_worker_reconcile_tick_invokes_template_poll(self):
        from services.worker import jobs as worker_jobs
        repo = SimpleNamespace(reconcile_stale=lambda: 2)
        with patch("services.worker.reconciliation.PostgresJobRepository", return_value=repo), \
             patch("services.template_documents.reconciliation.reconcile_pending_template_parse_jobs",
                   return_value=1) as poll, \
             patch("services.workbench.command_worker.reconcile_pending_workbench_messages", return_value=0), \
             patch("services.workbench.generation_workflow.reconcile_workbench_generation", return_value=0), \
             patch("services.workbench.layout_jobs.LayoutJobRepository") as layout:
            layout.return_value.requeue_local_reconciling.return_value = 0
            self.assertEqual(worker_jobs.reconcile_stale(), 3)
        poll.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
