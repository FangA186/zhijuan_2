"""Local GPT Responses gateway with persistent per-request accounting."""
from __future__ import annotations

import hmac
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Callable

if __package__:
    from tools.live_budget_responses import declared_role, model_allowed_for_role, prepare_request, response_metadata, trusted_run_ref
    from tools.live_budget_ledger import MAX_BODY_BYTES, MAX_OUTPUT_TOKENS, MAX_PLANNER_OUTPUT_TOKENS, MAX_TEMPLATE_PARSER_OUTPUT_TOKENS, MAX_STUDENT_AUTHOR_OUTPUT_TOKENS, _LedgerMissingError, reserve, record_result
    from tools.live_budget_receipts import bind_receipt
    from tools.live_budget_evidence import admission_context
    from tools.live_budget_admission import transition
    from tools.live_budget_status import BudgetStatusMixin
    from tools.live_budget_upstream import forward_upstream, ProviderHTTPError, is_known_provider_rejection
    from tools.live_budget_http_diagnostics import public_rejection_payload
else:
    from live_budget_responses import declared_role, model_allowed_for_role, prepare_request, response_metadata, trusted_run_ref
    from live_budget_ledger import MAX_BODY_BYTES, MAX_OUTPUT_TOKENS, MAX_PLANNER_OUTPUT_TOKENS, MAX_TEMPLATE_PARSER_OUTPUT_TOKENS, MAX_STUDENT_AUTHOR_OUTPUT_TOKENS, _LedgerMissingError, reserve, record_result
    from live_budget_receipts import bind_receipt
    from live_budget_evidence import admission_context
    from live_budget_admission import transition
    from live_budget_status import BudgetStatusMixin
    from live_budget_upstream import forward_upstream, ProviderHTTPError, is_known_provider_rejection
    from live_budget_http_diagnostics import public_rejection_payload


class BudgetProxy(BudgetStatusMixin):
    def __init__(self, ledger, internal_token: str, upstream_key: str,
                 forward: Callable[[bytes, str], tuple[int, bytes]] = forward_upstream):
        if not upstream_key:
            raise ValueError("Upstream credential is required")
        self.ledger = ledger
        self.internal_token = internal_token
        self.upstream_key = upstream_key
        self.forward = forward
        self.coverage_started_at = datetime.now(timezone.utc).isoformat()

    def _record_rejection(self, body: object, reason: str, status: int) -> None:
        """Best-effort negative admission: a pre-reservation rejection must leave evidence."""
        try:
            task_ref, role, model = admission_context(body)
            if task_ref:
                transition(self.ledger, task_ref, state="REJECTED", reason=reason, http_status=status)
        except Exception as exc:
            print(json.dumps({"event": "negative_admission_unavailable", "reason": reason,
                              "error_type": type(exc).__name__}), flush=True)

    def prepare(self, path: str, authorization: str, raw: bytes) -> tuple[int, bytes]:
        if not hmac.compare_digest(authorization, f"Bearer {self.internal_token}"):
            self._record_rejection(None, "unauthorized", 401)
            return 401, b'{"error":"unauthorized"}'
        if path not in {"/responses", "/v1/responses"}:
            self._record_rejection(None, "not_found", 404)
            return 404, b'{"error":"not_found"}'
        if len(raw) > MAX_BODY_BYTES:
            self._record_rejection(None, "body_too_large", 413)
            return 413, b'{"error":"body_too_large"}'
        parsed = None
        try:
            body = json.loads(raw)
            parsed = body
            if not isinstance(body, dict) or not isinstance(body.get("model"), str):
                raise ValueError()
            role = declared_role(body)
            task_ref, _, model = admission_context(body)
            if task_ref:
                try:
                    transition(self.ledger, task_ref, role=role, model=model, raw=raw, state="CLAIMED",
                               coverage_started_at=self.coverage_started_at)
                except Exception:
                    return 409, b'{"error":"admission_fence_unavailable_or_reused"}'
            if not model_allowed_for_role(body.get("model"), role):
                raise ValueError()
            body = prepare_request(body)
            cap = body.get("max_output_tokens", MAX_OUTPUT_TOKENS)
            if isinstance(cap, bool) or not isinstance(cap, int) or cap < 1:
                raise ValueError()
        except (ValueError, TypeError, KeyError):
            self._record_rejection(parsed, "unsupported_request", 400)
            return 400, b'{"error":"unsupported_request"}'
        except Exception:
            self._record_rejection(parsed, "strict_schema_unavailable", 503)
            return 503, b'{"error":"strict_schema_unavailable"}'
        body["max_output_tokens"] = (MAX_TEMPLATE_PARSER_OUTPUT_TOKENS if role in {"template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind"}
                                     else MAX_PLANNER_OUTPUT_TOKENS if role in {"planner", "planner_repair", "requirements_interpreter", "requirements_reviewer"}
                                     else MAX_STUDENT_AUTHOR_OUTPUT_TOKENS if role == "student_author"
                                     else min(cap, MAX_OUTPUT_TOKENS))
        prepared = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        if len(prepared) > MAX_BODY_BYTES:
            self._record_rejection(parsed, "body_too_large", 413)
            return 413, b'{"error":"body_too_large"}'
        return 200, prepared

    def mark_dispatch(self, body: dict) -> None:
        """Must persist dispatch intent before either upstream transport opens."""
        task_ref, _, _ = admission_context(body)
        if task_ref:
            transition(self.ledger, task_ref, state="DISPATCH_INTENT")

    def process(self, path: str, authorization: str, raw: bytes) -> tuple[int, bytes]:
        status, prepared = self.prepare(path, authorization, raw)
        if status != 200:
            return status, prepared
        body = json.loads(prepared)
        role = declared_role(body)
        if body['stream']:
            return 400, b'{"error":"stream_requires_stream_handler"}'
        try:
            reservation_id = reserve(self.ledger)
        except _LedgerMissingError:
            return 503, json.dumps({"error": "budget_proxy_ledger_missing",
                "reason": "PostgreSQL调用账本未就绪，请检查连接和数据库迁移"}, ensure_ascii=False).encode()
        try:
            bind_receipt(self.ledger, reservation_id, body)
        except Exception:
            record_result(self.ledger, reservation_id, "NOT_DISPATCHED", 503)
            return 503, b'{"error":"receipt_binding_unavailable"}'
        try:
            self.mark_dispatch(body)
            status, response = self.forward(prepared, self.upstream_key)
            payload = json.loads(response) if status == 200 else {}
            metadata = response_metadata(payload) if isinstance(payload, dict) else {}
            terminal = payload.get("status") if isinstance(payload, dict) else None
            outcome = ("SUCCEEDED" if terminal == "completed" else
                       "TRUNCATED_OUTPUT" if terminal == "incomplete" else
                       "UPSTREAM_ERROR" if terminal == "failed" else
                       "UNKNOWN" if status == 200 else "UPSTREAM_ERROR")
            record_result(self.ledger, reservation_id, outcome, status,
                          json.dumps(metadata).encode() if metadata else b"")
            return status, response if status == 200 else b'{"error":"upstream_rejected"}'
        except ProviderHTTPError as exc:
            known = is_known_provider_rejection(exc.status)
            record_result(self.ledger, reservation_id, "UPSTREAM_ERROR" if known else "UNKNOWN", exc.status,
                          json.dumps(exc.metadata).encode())
            return 502, public_rejection_payload(
                known, exc.status, exc.metadata.get("provider_error_code"), exc.metadata.get("provider_error_type"),
            )
        except Exception as exc:
            print(json.dumps({"event": "proxy_request_error", "error_type": type(exc).__name__, "reservation": reservation_id}), flush=True)
            try:
                record_result(self.ledger, reservation_id, "UNKNOWN")
            except Exception:
                pass
            return 502, b'{"error":"upstream_result_unknown"}'


def handler_for(proxy: BudgetProxy):
    if __package__:
        from tools.live_budget_proxy_http import handler_for as make_handler
    else:
        from live_budget_proxy_http import handler_for as make_handler
    return make_handler(proxy)


def main() -> None:
    if __package__:
        from tools.live_budget_proxy_cli import run_proxy_server
    else:
        from live_budget_proxy_cli import run_proxy_server
    run_proxy_server(BudgetProxy, handler_for)


if __name__ == "__main__":
    main()
