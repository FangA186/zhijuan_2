"""Read-only budget status endpoint for the local gateway."""
from __future__ import annotations
import hmac
import json
import psycopg
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
try:
    from tools.live_budget_ledger import RUN_NAME, RESERVE_CNY, MAX_OUTPUT_TOKENS, MAX_TEMPLATE_PARSER_OUTPUT_TOKENS
    from tools.deepseek_json_contract import output_schema
    from tools.live_budget_receipts import ReceiptConflictError, ReceiptUnavailableError, read_receipt
    from tools.live_budget_evidence import (EvidenceUnavailableError, build_dispatch_evidence,
                                            read_negative_admissions)
except ModuleNotFoundError:
    from live_budget_ledger import RUN_NAME, RESERVE_CNY, MAX_OUTPUT_TOKENS, MAX_TEMPLATE_PARSER_OUTPUT_TOKENS
    from deepseek_json_contract import output_schema
    from live_budget_receipts import ReceiptConflictError, ReceiptUnavailableError, read_receipt
    from live_budget_evidence import (EvidenceUnavailableError, build_dispatch_evidence,
                                      read_negative_admissions)


def strict_schemas_ready(schema_dir: Optional[Path] = None) -> bool:
    root = schema_dir or (Path(__file__).resolve().parents[1] / "contracts")
    if schema_dir is None and not (root / "candidate.schema.json").is_file():
        root = Path("/app/contracts")
    files = ("student-candidate.schema.json", "candidate.schema.json", "blueprint-design.schema.json", "question-review.schema.json",
             "template-structure-v1.schema.json", "workbench-command-v1.schema.json")
    try:
        for filename in files:
            schema = json.loads((root / filename).read_text(encoding="utf-8"))
            if not isinstance(schema, dict) or schema.get("type") != "object":
                return False
        for role in ("student_author", "planner", "author", "reviewer", "solver", "template_parser",
                     "template_structure_parser", "template_structure_repair", "template_semantic_rebind", "workbench_command"):
            if not isinstance(output_schema(role), dict):
                return False
    except Exception:
        return False
    return True

class BudgetStatusMixin:
    def models(self, path: str, authorization: str) -> tuple[int, bytes]:
        if not hmac.compare_digest(authorization, f"Bearer {self.internal_token}"):
            return 401, b'{"error":"unauthorized"}'
        if path not in {"/models", "/v1/models"}:
            return 404, b'{"error":"not_found"}'
        if not strict_schemas_ready():
            return 503, b'{"error":"strict_schema_unavailable"}'
        try:
            from tools.live_budget_responses import configured_model
        except ModuleNotFoundError:
            from live_budget_responses import configured_model
        payload = {"object": "list", "data": [{"id": configured_model(), "object": "model",
                  "created": 0, "owned_by": "custom:totokens"}]}
        return 200, json.dumps(payload).encode()

    def receipt(self, authorization: str, task_ref: str) -> tuple[int, bytes]:
        """GET one exact parser usage receipt; this path never bootstraps the ledger."""
        if not self.internal_token:
            return 503, b'{"error":"budget_proxy_not_configured"}'
        if not hmac.compare_digest(authorization, f"Bearer {self.internal_token}"):
            return 401, b'{"error":"unauthorized"}'
        try:
            result = read_receipt(self.ledger, task_ref)
        except ValueError:
            return 400, b'{"error":"invalid_task_ref"}'
        except ReceiptConflictError:
            return 409, b'{"error":"ambiguous_receipt"}'
        except ReceiptUnavailableError:
            return 503, b'{"error":"receipt_unavailable"}'
        if result is None:
            return 404, b'{"error":"receipt_not_found"}'
        return 200, json.dumps(result, ensure_ascii=False).encode()

    # ── Internal budget-status endpoint (read-only, C3 contract) ──────────

    def _read_budget_row(self) -> tuple[int, int] | None:
        """Return (calls, reserved_cny) from the budget table, or None."""
        if not self.ledger.available():
            return None
        with closing(self.ledger.connect(readonly=True)) as db:
            row = db.execute(
                "SELECT calls, reserved_cny FROM budget WHERE name=%s", (RUN_NAME,)
            ).fetchone()
        return row if row else None

    def _count_pending(self) -> int:
        """Count reservations in RESERVED or UNKNOWN status."""
        if not self.ledger.available():
            return 0
        with closing(self.ledger.connect(readonly=True)) as db:
            row = db.execute(
                "SELECT COUNT(*) FROM reservations WHERE name=%s AND status IN (%s, %s)",
                (RUN_NAME, "RESERVED", "UNKNOWN"),
            ).fetchone()
        return row[0] if row else 0

    def budget_status(self, authorization: str, query_params: dict[str, str] = None
                      ) -> tuple[int, bytes]:
        """GET /internal/budget — read‑only snapshot of current budget state."""
        if not self.internal_token:
            return 503, json.dumps({
                "error": "budget_proxy_not_configured",
                "reason": "预算代理未启用：ZHIJUAN_BUDGET_PROXY_TOKEN 未配置",
            }, ensure_ascii=False).encode()
        if not hmac.compare_digest(authorization, f"Bearer {self.internal_token}"):
            return 401, b'{"error":"unauthorized"}'

        checked_at = datetime.now(timezone.utc).isoformat()
        try:
            row = self._read_budget_row()
            pending_count = self._count_pending()
        except psycopg.Error:
            row = None
        if row is None:
            # Fail closed: a missing/unreadable ledger must not look like a
            # brand-new 20-request/30-CNY quota. Re-read requests must surface
            # BUDGET_UNAVAILABLE so admission cannot proceed on unknown state.
            return 503, json.dumps({
                "error": "budget_proxy_ledger_missing",
                "reason": "PostgreSQL调用账本未就绪，请检查连接和数据库迁移",
            }, ensure_ascii=False).encode()
        calls, reserved_cny = row

        # Keep validating the legacy query parameter; it no longer gates calls.
        if query_params and "min_requests" in query_params:
            raw = query_params["min_requests"].strip()
            if not raw.isdigit() or int(raw) < 1:
                return 400, json.dumps({
                    "error": "invalid_min_requests",
                    "reason": "min_requests 必须是正整数",
                }, ensure_ascii=False).encode()

        payload = {
            "run_id": RUN_NAME,
            "output_contract": {"version": "strict-json-v3", "response_format": "strict_function_result",
                                "max_output_tokens": MAX_OUTPUT_TOKENS, "format_retry_limit": 1,
                                "role_output_caps": {"default": MAX_OUTPUT_TOKENS,
                                    "template_parser": MAX_TEMPLATE_PARSER_OUTPUT_TOKENS}},
            "calls": calls,
            "max_requests": None,
            "reserved_cny": reserved_cny,
            "max_reserved_cny": None,
            "remaining_requests": None,
            "remaining_cny": None,
            "reserve_per_request_cny": RESERVE_CNY,
            "pending_count": pending_count,
            "limit_enabled": False,
            "sufficient": True,
            "reason_code": "BUDGET_OK",
            "shortfall": {"requests": 0, "cny": 0},
            "estimate_note": "本地请求与金额不设上限；记录只用于对账",
            "checked_at": checked_at,
        }
        return 200, json.dumps(payload, ensure_ascii=False).encode()

    # ── Internal negative-evidence endpoints (read-only) ─────────────────

    def _evidence_guard(self, authorization: str) -> tuple[int, bytes] | None:
        if not self.internal_token:
            return 503, b'{"error":"budget_proxy_not_configured"}'
        if not hmac.compare_digest(authorization, f"Bearer {self.internal_token}"):
            return 401, b'{"error":"unauthorized"}'
        return None

    def dispatch_evidence(self, authorization: str, task_ref: str,
                          since) -> tuple[int, bytes]:
        """GET /internal/dispatch-evidence — never-dispatched attestation for one task_ref."""
        guarded = self._evidence_guard(authorization)
        if guarded:
            return guarded
        try:
            payload = build_dispatch_evidence(self.ledger, task_ref, since)
        except ValueError:
            return 400, b'{"error":"invalid_query"}'
        except EvidenceUnavailableError:
            return 503, b'{"error":"evidence_unavailable"}'
        return 200, json.dumps(payload, ensure_ascii=False).encode()

    def negative_admissions(self, authorization: str, task_ref, limit) -> tuple[int, bytes]:
        """GET /internal/negative-admissions — pre-reservation rejection records."""
        guarded = self._evidence_guard(authorization)
        if guarded:
            return guarded
        try:
            rows = read_negative_admissions(self.ledger, task_ref, int(limit) if limit else 100)
        except ValueError:
            return 400, b'{"error":"invalid_query"}'
        except EvidenceUnavailableError:
            return 503, b'{"error":"evidence_unavailable"}'
        return 200, json.dumps(rows, ensure_ascii=False).encode()
