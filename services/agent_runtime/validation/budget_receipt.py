"""Attach only task-bound token usage from the existing read-only relay receipt."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
import time
import re
from urllib.parse import urlsplit, urlunsplit

from ..contract import AgentResult as RunResult


PARSER_ROLES = {"requirements_interpreter", "planner_repair", "student_author", "planner", "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind", "style_advisor", "answer_layout_reader", "material_image_reader", "draft_author", "paper_editor", "scoring_planner", "paper_reviewer", "draft_layout_mapper", "answer_author"}
USAGE_FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens")
RECEIPT_STATUSES = {"RESERVED", "UNKNOWN", "SUCCEEDED", "SUCCEEDED_USAGE_UNKNOWN", "UPSTREAM_ERROR",
                    "INVALID_OUTPUT", "TRUNCATED_OUTPUT"}
NEVER_DISPATCHED_CODE = "HERMES_RECONCILED_NEVER_DISPATCHED"


def _trusted_usage(receipt, task_ref):
    usage = receipt.get("usage")
    valid = isinstance(usage, dict) and all(
        isinstance(usage.get(key), int) and not isinstance(usage.get(key), bool) and usage[key] >= 0
        for key in USAGE_FIELDS)
    if not valid or usage["prompt_tokens"] + usage["completion_tokens"] != usage["total_tokens"]:
        return {}
    return {**usage, "source": "budget_proxy", "task_ref": task_ref}


def _unknown(result: RunResult, usage=None, code="HERMES_UPSTREAM_RESULT_UNKNOWN") -> RunResult:
    return RunResult("UNKNOWN", None, result.provider_request_ids, usage or {}, code)


def _normalize_since(value) -> str | None:
    """Accept native epoch seconds, ISO text, or datetime; unparseable values never widen the window."""
    try:
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()
        if isinstance(value, datetime):
            return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()
        if isinstance(value, str):
            parsed = datetime.fromisoformat(value)
            return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).isoformat()
    except (ValueError, TypeError, OSError, OverflowError):
        return None
    return None


def _dispatch_evidence(request, settings, http_get, since: str | None) -> dict | None:
    parsed = urlsplit(settings.budget_internal_url)
    if not parsed.scheme or not parsed.netloc:
        return None
    url = urlunsplit((parsed.scheme, parsed.netloc, "/internal/dispatch-evidence", "", ""))
    params = {"task_ref": request.task_ref}
    if since:
        params["since"] = since
    try:
        response = http_get(url, params=params,
                            headers={"Authorization": f"Bearer {settings.budget_proxy_token}"}, timeout=3.0)
        payload = response.json() if response.status_code == 200 else None
    except Exception:
        return None
    if not isinstance(payload, dict) or payload.get("task_ref") != request.task_ref:
        return None
    if since and payload.get("since") != since:
        return None
    return payload


def _fold_never_dispatched(request, result: RunResult, *, settings, http_get,
                           since) -> RunResult | None:
    """Consume an explicit fenced rejection; ledger absence is never proof."""
    if (result.status != "FAILED" or result.usage or result.provider_request_ids
            or not isinstance(getattr(request, "task_ref", None), str)):
        return None
    since = _normalize_since(since)
    if since is None:
        return None
    payload = _dispatch_evidence(request, settings, http_get, since)
    if not payload or payload.get("verdict") != "NEVER_DISPATCHED":
        return None
    if (payload.get("proof_version") != "admission-fence-v1"
            or payload.get("role") != request.role or payload.get("model") != request.model_id
            or payload.get("bound_receipts") != [] or payload.get("ambiguous_unbound") != []):
        return None
    fence_id, digest = payload.get("fence_id"), payload.get("request_sha256")
    if not isinstance(fence_id, str) or not fence_id or not isinstance(digest, str):
        return None
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        return None
    negatives = payload.get("negative_admissions")
    if not isinstance(negatives, list) or len(negatives) != 1 or not isinstance(negatives[0], dict):
        return None
    rejection = negatives[0]
    bindings = {"task_ref": request.task_ref, "role": request.role, "model": request.model_id,
                "fence_id": fence_id, "request_sha256": digest}
    if any(rejection.get(key) != value for key, value in bindings.items()):
        return None
    status, reason = rejection.get("http_status"), rejection.get("reason")
    if (rejection.get("kind") != "NOT_DISPATCHED" or rejection.get("state") != "REJECTED"
            or not isinstance(status, int)
            or isinstance(status, bool) or not 400 <= status <= 599
            or not isinstance(reason, str) or not reason
            or payload.get("reason") != reason or payload.get("http_status") != status
            or _normalize_since(rejection.get("created_at")) is None):
        return None
    coverage = _normalize_since(payload.get("coverage_started_at"))
    created, checked = _normalize_since(rejection.get("created_at")), _normalize_since(payload.get("checked_at"))
    if (coverage is None or checked is None or rejection.get("coverage_started_at") != coverage
            or not datetime.fromisoformat(coverage) <= datetime.fromisoformat(since)
            <= datetime.fromisoformat(created) <= datetime.fromisoformat(checked)):
        return None
    return RunResult("FAILED", None, result.provider_request_ids, {}, NEVER_DISPATCHED_CODE)


def attach_budget_receipt(request, result, *, settings, http_get, sleep=time.sleep, since=None):
    if not isinstance(result, RunResult) or request.role not in PARSER_ROLES:
        return result
    if getattr(result, "engine", "") == "deepseek_harness":
        # dsh reports provider usage on the assistant/message event; no relay receipt
        # exists for it, so trust the recorded usage instead of folding to UNKNOWN.
        usage = dict(result.usage or {})
        if isinstance(usage.get("total_tokens"), int):
            usage.update({"source": "dsh_events", "task_ref": request.task_ref})
        return replace(result, usage=usage)
    if (result.status == "TIMED_OUT" and result.error_code == "DEADLINE_EXPIRED_BEFORE_ADMISSION"
            and result.payload is None and not result.usage and not result.provider_request_ids):
        deadline = _normalize_since(getattr(request, "deadline_utc", None))
        if deadline and datetime.fromisoformat(deadline) <= datetime.now(timezone.utc):
            return replace(result, status="FAILED", error_code="HERMES_DEADLINE_EXPIRED_BEFORE_ADMISSION")
    token, parsed = settings.budget_proxy_token, urlsplit(settings.budget_internal_url)
    if not token or not parsed.scheme or not parsed.netloc:
        return _unknown(result)
    url = urlunsplit((parsed.scheme, parsed.netloc, "/internal/receipts", "", ""))
    receipt = None
    receipt_missing = False
    try:
        for attempt in range(3):
            response = http_get(url, params={"task_ref": request.task_ref},
                headers={"Authorization": f"Bearer {token}"}, timeout=3.0)
            receipt_missing = response.status_code == 404
            receipt = response.json() if response.status_code == 200 else None
            if not isinstance(receipt, dict) or receipt.get("status") != "RESERVED":
                break
            if attempt < 2:
                sleep(0.1)
    except Exception:
        receipt = None
    if (not isinstance(receipt, dict) or receipt.get("task_ref") != request.task_ref
            or receipt.get("role") != request.role or receipt.get("model") != request.model_id
            or receipt.get("status") not in RECEIPT_STATUSES):
        folded = (_fold_never_dispatched(request, result, settings=settings, http_get=http_get, since=since)
                  if receipt_missing else None)
        if folded is not None:
            return folded
        return _unknown(result)
    status = receipt.get("status")
    usage = _trusted_usage(receipt, request.task_ref)
    terminal = receipt.get('terminal_event')
    execution = receipt.get('execution_status')
    if (status != 'RESERVED' and receipt.get('terminal_evidence_source') in {'provider_sse','proxy_structured_log'}
            and (terminal, execution) in {('response.failed','FAILED'),('response.incomplete','INCOMPLETE')}):
        code = 'HERMES_PROVIDER_TERMINAL_FAILED' if execution == 'FAILED' else 'HERMES_PROVIDER_OUTPUT_INCOMPLETE'
        return RunResult('FAILED', None, result.provider_request_ids, usage, code)
    if status in {"UNKNOWN", "RESERVED"}:
        # 收据未知只说明费用未知；运行注册表已证明的终态失败不被收据压回 UNKNOWN。
        if (result.status == "FAILED" and result.payload is None and not result.provider_request_ids
                and result.error_code in {"HERMES_RECONCILED_TERMINAL", "HERMES_RECONCILED_RUN_NOT_FOUND"}):
            return replace(result, usage=usage)
        return _unknown(result, usage)
    if result.status == "SUCCEEDED" and status not in {"SUCCEEDED", "SUCCEEDED_USAGE_UNKNOWN"}:
        return _unknown(result)
    return replace(result, usage=usage)
