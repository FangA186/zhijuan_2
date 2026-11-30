"""Offline tests: parser FAILED folds only with proxy-authoritative never-dispatched proof."""
import unittest
from types import SimpleNamespace

from reference_code.adapter_contract import RunRequest, RunResult
from services.hermes_adapter.budget_receipt import (NEVER_DISPATCHED_CODE,
                                                    attach_budget_receipt)
from services.workbench.structure_runtime import TemplateStructureRuntime


TASK_REF = "workbench-structure-job-1"
EVIDENCE_URL = "http://budget.local/internal/dispatch-evidence"
RECEIPTS_URL = "http://budget.local/internal/receipts"


def _attestation(verdict, since=None, integrity=True):
    rejection = {"task_ref": TASK_REF, "role": "template_semantic_rebind", "model": "gpt-5.6-sol",
                 "kind": "NOT_DISPATCHED", "state": "REJECTED", "fence_id": "fence-1", "request_sha256": "a" * 64,
                 "reason": "strict_schema_unavailable", "http_status": 503,
                 "created_at": "2026-10-20T03:00:00+00:00",
                 "coverage_started_at": "2026-10-20T00:00:00+00:00"}
    return {"task_ref": TASK_REF, "since": since, "proof_version": "admission-fence-v1",
            "fence_id": "fence-1", "request_sha256": "a" * 64,
            "coverage_started_at": "2026-10-20T00:00:00+00:00",
            "role": "template_semantic_rebind", "model": "gpt-5.6-sol",
            "reason": "strict_schema_unavailable", "http_status": 503,
            "ledger": {"run_name": "zhijuan-workflow-20260922", "calls": 1024,
                       "reservation_rows": 1024, "append_only_integrity": integrity},
            "bound_receipts": [], "ambiguous_unbound": [], "negative_admissions": [rejection],
            "verdict": verdict, "checked_at": "2026-10-20T08:00:00+00:00"}


class _Http:
    def __init__(self, receipts_status=404, evidence=None):
        self.receipts_status, self.evidence, self.calls = receipts_status, evidence, []

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if url == RECEIPTS_URL:
            return SimpleNamespace(status_code=self.receipts_status, json=lambda: {})
        if url == EVIDENCE_URL:
            payload = self.evidence
            return SimpleNamespace(status_code=200 if payload is not None else 503,
                                   json=lambda: payload)
        raise AssertionError(f"unexpected url {url}")


class NeverDispatchedFoldTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(budget_proxy_token="fake-token",
                                        budget_internal_url="http://budget.local/internal/budget")
        self.request = SimpleNamespace(task_ref=TASK_REF, role="template_semantic_rebind",
                                       model_id="gpt-5.6-sol")

    def _attach(self, http, result, since=None):
        return attach_budget_receipt(self.request, result, settings=self.settings,
                                     http_get=http, since=since)

    def test_failed_with_never_dispatched_proof_folds_to_failed(self):
        since = "2026-10-20T02:59:30.202964+00:00"
        http = _Http(evidence=_attestation("NEVER_DISPATCHED", since))
        result = RunResult("FAILED", None, (), {}, "HERMES_RECONCILED_TERMINAL")
        folded = self._attach(http, result, since=since)
        self.assertEqual(folded.status, "FAILED")
        self.assertEqual(folded.error_code, NEVER_DISPATCHED_CODE)
        self.assertEqual(folded.usage, {})
        self.assertIsNone(folded.payload)
        evidence_calls = [call for call in http.calls if call[0] == EVIDENCE_URL]
        self.assertEqual(evidence_calls[0][1]["params"],
                         {"task_ref": TASK_REF, "since": since})

    def test_failed_with_ambiguous_rows_keeps_unknown(self):
        http = _Http(evidence=_attestation("AMBIGUOUS_ROWS_PRESENT"))
        result = RunResult("FAILED", None, (), {}, "HERMES_RECONCILED_TERMINAL")
        folded = self._attach(http, result, since="2026-10-20T02:59:30+00:00")
        self.assertEqual(folded.status, "UNKNOWN")
        self.assertEqual(folded.error_code, "HERMES_UPSTREAM_RESULT_UNKNOWN")

    def test_failed_with_broken_integrity_or_bad_verdict_keeps_unknown(self):
        result = RunResult("FAILED", None, (), {}, "HERMES_RECONCILED_TERMINAL")
        for evidence in ({**_attestation("NEVER_DISPATCHED"), "proof_version": "legacy"},
                         _attestation("BOUND_RECEIPT_EXISTS"), None):
            folded = self._attach(_Http(evidence=evidence), result, since="2026-10-20T02:59:30+00:00")
            self.assertEqual(folded.status, "UNKNOWN")

    def test_unknown_result_and_missing_token_never_fold(self):
        result = RunResult("UNKNOWN", None, (), {}, "HERMES_RECONCILIATION_PENDING")
        self.assertEqual(self._attach(_Http(evidence=_attestation("NEVER_DISPATCHED")),
                                      result).status, "UNKNOWN")
        self.settings.budget_proxy_token = ""
        folded = self._attach(_Http(evidence=_attestation("NEVER_DISPATCHED")),
                              RunResult("FAILED", None, (), {}, "HERMES_RECONCILED_TERMINAL"))
        self.assertEqual(folded.status, "UNKNOWN")

    def test_bound_receipt_exists_never_folds_and_keeps_trusted_usage(self):
        receipt = {"task_ref": TASK_REF, "role": "template_semantic_rebind", "model": "gpt-5.6-sol",
                   "status": "SUCCEEDED", "usage": {"prompt_tokens": 2, "completion_tokens": 3,
                                                    "total_tokens": 5}}
        calls = []

        def get(url, **kwargs):
            calls.append(url)
            if url == RECEIPTS_URL:
                return SimpleNamespace(status_code=200, json=lambda: receipt)
            raise AssertionError("a bound receipt must short-circuit the evidence query")

        result = RunResult("FAILED", None, (), {}, "HERMES_OUTPUT_INVALID")
        attached = attach_budget_receipt(self.request, result, settings=self.settings,
                                         http_get=get, since="2026-10-20T02:59:30+00:00")
        self.assertEqual(attached.status, "FAILED")
        self.assertEqual(attached.error_code, "HERMES_OUTPUT_INVALID")
        self.assertEqual(attached.usage["total_tokens"], 5)
        self.assertEqual(calls, [RECEIPTS_URL])

    def test_since_accepts_native_epoch_seconds(self):
        http = _Http(evidence=_attestation("NEVER_DISPATCHED",
                                           "2026-10-20T02:59:30.916537+00:00"))
        result = RunResult("FAILED", None, (), {}, "HERMES_RECONCILED_TERMINAL")
        folded = self._attach(http, result, since=1792465170.916537)
        self.assertEqual(folded.status, "FAILED")
        params = [call for call in http.calls if call[0] == EVIDENCE_URL][0][1]["params"]
        self.assertEqual(params["since"], "2026-10-20T02:59:30.916537+00:00")


class StructureReconcileFoldTests(unittest.TestCase):
    def test_reconcile_passes_job_created_at_and_folds(self):
        from unittest.mock import patch
        from services.api.settings import settings

        class _Relay:
            @staticmethod
            def _request(method, path):
                assert (method, path) == ("GET", "/v1/runs/run_failed123456")
                return SimpleNamespace(status_code=200, json=lambda: {
                    "run_id": "run_failed123456", "status": "failed", "completed": False,
                    "partial": False, "usage": None, "created_at": 1792465170.916537})

            @staticmethod
            def get_terminal(run_ref):
                return {"run_id": "run_failed123456", "status": "failed", "completed": False,
                        "partial": False, "usage": None, "created_at": 1792465170.916537}

        class Runtime(TemplateStructureRuntime):
            def __init__(self):
                super().__init__(SimpleNamespace(_template_parser_transport=_Relay(),
                                                  get_terminal=_Relay.get_terminal))

            def require_isolated_profile(self): pass

            def _request(self, job, bundle):
                return RunRequest(task_ref=f"workbench-structure-{job['job_id']}", provider="custom:totokens",
                    model_id="gpt-5.6-sol", role="template_semantic_rebind", input_payload={},
                    schema_name="native_semantic_rebind_v1", skill_bundle_hash="", policy_hash="",
                    max_iterations=1, deadline_utc=job["deadline_utc"], capability_grant_ref="c")

        created_at = "2026-10-20T02:59:30.202964+00:00"
        job = {"job_id": "job-1", "template_id": "template-1", "created_at": created_at,
               "deadline_utc": "2026-10-20T03:30:00+00:00", "semantic_rebind": True}
        seen = {}

        def get(url, **kwargs):
            seen[url] = kwargs
            if url.endswith("/internal/receipts"):
                return SimpleNamespace(status_code=404, json=lambda: {})
            return SimpleNamespace(status_code=200,
                                   json=lambda: _attestation("NEVER_DISPATCHED", created_at))

        with patch.object(settings, "budget_proxy_token", "fake-token"), \
                patch.object(settings, "budget_internal_url", "http://budget.local/internal/budget"), \
                patch("services.template_documents.runtime.httpx.get", get):
            result = Runtime().reconcile(job, {"segments": []}, "run_failed123456")
        self.assertEqual(result.status, "FAILED")
        self.assertEqual(result.error_code, NEVER_DISPATCHED_CODE)
        evidence_url = [url for url in seen if url.endswith("dispatch-evidence")][0]
        self.assertEqual(seen[evidence_url]["params"],
                         {"task_ref": "workbench-structure-job-1", "since": created_at})


if __name__ == "__main__":
    unittest.main()
