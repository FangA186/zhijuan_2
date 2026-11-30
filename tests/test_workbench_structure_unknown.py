"""Fake-only complete worker path for unknown Responses outcome and progress projection."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from reference_code.adapter_contract import RunResult
from services.api.settings import settings
from services.workbench import structure_worker
from services.workbench.structure_runtime import TemplateStructureRuntime
from services.workbench.structure_feedback import project_template_task
from services.hermes_adapter.budget_receipt import attach_budget_receipt
from services.template_documents.reconciliation import _reconcile_structure


class _Response:
    status_code = 200

    @staticmethod
    def json():
        return {"task_ref": "workbench-structure-job-1", "role": "template_structure_parser",
            "model": "gpt-5.6-sol", "status": "UNKNOWN", "usage": None}


class _Jobs:
    def __init__(self, job):
        self.jobs = self
        self.job = dict(job)
        self.dsn, self.psycopg = "fake", object()

    def get_by_job_id(self, job_id):
        return dict(self.job) if self.job["job_id"] == job_id else None

    def get(self, job_id):
        return self.get_by_job_id(job_id)

    def replace(self, job, expected):
        if self.job["version"] != expected:
            raise RuntimeError("conflict")
        self.job = dict(job)
        return dict(self.job)


class _Templates:
    @staticmethod
    def get_source_snapshot(_template_id): return {"template_id": "template-1"}
    @staticmethod
    def get_source_bundle(_template_id): return {"complete": True, "errors": [], "pages": [{"page": 1}]}


class _Relay:
    def _request(self, method, path):
        assert method == "GET" and path == "/v1/runs/run_fake123456"
        return SimpleNamespace(status_code=200, json=lambda: {"run_id": "run_fake123456",
            "status": "completed", "completed": True, "partial": False, "output": "{truncated"})


class _Adapter:
    _template_parser_transport = _Relay()
    _transport = SimpleNamespace(base_url="http://author")
    _solver_transport = SimpleNamespace(base_url="http://solver")

    def run_stage(self, request, emit, _cancelled):
        emit({"event": "hermes_run_admitted", "task_ref": request.task_ref, "run_id": "run_fake123456"})
        emit({"event": "activity", "task_ref": request.task_ref, "run_id": "run_fake123456",
            "data": {"event": "message.delta", "delta": "{\"title\":\"private fragment"}})
        emit({"event": "activity", "task_ref": request.task_ref, "run_id": "run_fake123456",
            "data": {"event": "run.result", "output": "private full response"}})
        emit({"event": "hermes_run_completed", "task_ref": request.task_ref,
            "run_id": "run_fake123456", "native_status": "completed", "output_valid": False,
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}})
        return RunResult("FAILED", None, (), {"prompt_tokens": 0, "completion_tokens": 0,
            "total_tokens": 0}, "HERMES_OUTPUT_INVALID")


class _Runtime(TemplateStructureRuntime):
    def require_isolated_profile(self): pass


class StructureUnknownTests(unittest.TestCase):
    def test_disabled_or_not_due_reconcile_is_get_only_noop(self):
        job = {"job_id": "j", "status": "RECONCILING", "reconcile_auto_poll": False}
        self.assertIs(_reconcile_structure(job, None, object(), force=False), job)
        job = {"job_id": "j", "status": "RECONCILING", "reconcile_auto_poll": True,
            "next_reconcile_at": "2999-01-01T00:00:00+00:00"}
        self.assertIs(_reconcile_structure(job, None, object(), force=False), job)

    @staticmethod
    def _request():
        return SimpleNamespace(task_ref="workbench-structure-job-1",
            role="template_structure_parser", model_id="gpt-5.6-sol")

    @staticmethod
    def _settings():
        return SimpleNamespace(budget_proxy_token="fake-token",
            budget_internal_url="http://budget.local/internal/budget")

    @staticmethod
    def _receipt(status, usage=None):
        return _Response.json() | {"status": status, "usage": usage}

    def test_reserved_receipt_is_read_again_and_trusted_usage_replaces_native_zero(self):
        values = [self._receipt("RESERVED"), self._receipt("SUCCEEDED", {
            "prompt_tokens": 8, "completion_tokens": 3, "total_tokens": 11})]
        calls, sleeps = [], []

        def get(url, **kwargs):
            calls.append((url, kwargs))
            return SimpleNamespace(status_code=200, json=lambda: values.pop(0))

        result = RunResult("SUCCEEDED", {"safe": True}, (), {"prompt_tokens": 0,
            "completion_tokens": 0, "total_tokens": 0}, None)
        attached = attach_budget_receipt(self._request(), result, settings=self._settings(),
            http_get=get, sleep=sleeps.append)
        self.assertEqual(attached.status, "SUCCEEDED")
        self.assertEqual(attached.usage["total_tokens"], 11)
        self.assertEqual(attached.usage["source"], "budget_proxy")
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleeps, [0.1])

    def test_known_terminal_with_unknown_usage_clears_native_zero_and_invalid_json_stays_failed(self):
        request = self._request()
        success = RunResult("SUCCEEDED", {"safe": True}, (), {"prompt_tokens": 0,
            "completion_tokens": 0, "total_tokens": 0}, None)
        unknown_usage = self._receipt("SUCCEEDED_USAGE_UNKNOWN")
        response = SimpleNamespace(status_code=200, json=lambda: unknown_usage)
        clean = attach_budget_receipt(request, success, settings=self._settings(), http_get=lambda *_a, **_k: response)
        self.assertEqual(clean.status, "SUCCEEDED")
        self.assertEqual(clean.usage, {})

        invalid = RunResult("FAILED", None, (), {}, "HERMES_OUTPUT_INVALID")
        completed = self._receipt("SUCCEEDED", {"prompt_tokens": 2,
            "completion_tokens": 3, "total_tokens": 5})
        response = SimpleNamespace(status_code=200, json=lambda: completed)
        failed = attach_budget_receipt(request, invalid, settings=self._settings(), http_get=lambda *_a, **_k: response)
        self.assertEqual(failed.status, "FAILED")
        self.assertEqual(failed.error_code, "HERMES_OUTPUT_INVALID")
        self.assertEqual(failed.usage["total_tokens"], 5)

        unknown = self._receipt("UNKNOWN", {"prompt_tokens": 7,
            "completion_tokens": 4, "total_tokens": 11})
        response = SimpleNamespace(status_code=200, json=lambda: unknown)
        pending = attach_budget_receipt(request, success, settings=self._settings(), http_get=lambda *_a, **_k: response)
        self.assertEqual(pending.status, "UNKNOWN")
        self.assertEqual(pending.usage["total_tokens"], 11)
        self.assertEqual(pending.usage["source"], "budget_proxy")

    def test_worker_reconciles_unknown_receipt_and_never_persists_native_zero(self):
        job = {"job_id": "job-1", "job_kind": "template_parse", "template_id": "template-1",
            "output_mode": "structure_only", "status": "QUEUED", "stage": "queued", "version": 1,
            "created_at": "2026-10-11T00:00:00+00:00", "deadline_utc": "2999-10-11T01:00:00+00:00",
            "workbench_session_id": "session-1", "workbench_session_version": 2,
            "workbench_message_id": "message-1", "usage_status": "unknown", "usage_runs": []}
        jobs = _Jobs(job)

        class Runtime(_Runtime):
            def __init__(self): super().__init__(_Adapter())

        with patch.object(structure_worker, "ParseJobRepository", lambda _repo: jobs), \
                patch.object(structure_worker, "TemplateDocumentRepository", lambda _jobs: _Templates()), \
                patch.object(structure_worker, "TemplateStructureRuntime", Runtime), \
                patch.object(settings, "deepseek_model_id", "gpt-5.6-sol"), \
                patch.object(settings, "budget_internal_url", "http://budget.local/internal/budget"), \
                patch.object(settings, "budget_proxy_token", "fake-token"), \
                patch("services.template_documents.runtime.httpx.get", return_value=_Response()):
            structure_worker.run_structure_parse_job("job-1", repository=jobs)

        saved = jobs.job
        self.assertEqual(saved["status"], "RECONCILING")
        self.assertEqual(saved["error_code"], "HERMES_UPSTREAM_RESULT_UNKNOWN")
        self.assertEqual(saved.get("usage_runs"), [])
        self.assertEqual(saved["usage_status"], "unknown")
        self.assertEqual(saved["hermes_run_id"], "run_fake123456")
        task = project_template_task(saved, "job-1")
        self.assertEqual(task["error_code"], "HERMES_UPSTREAM_RESULT_UNKNOWN")
        self.assertEqual(task["feedback"]["source_pages"], 1)
        self.assertEqual(task["feedback"]["received_chars"], len('{"title":"private fragment'))
        self.assertEqual(task["feedback"]["message"], "解析结果尚未确认，正在等待只读核对")
        serialized = json.dumps(task["feedback"], ensure_ascii=False)
        self.assertNotIn("private", serialized)
        self.assertNotIn('"output":', serialized)


if __name__ == "__main__":
    unittest.main()
