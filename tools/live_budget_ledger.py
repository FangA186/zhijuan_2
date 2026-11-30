"""Persistent accounting for the local GPT Responses gateway."""
from __future__ import annotations
import json
import psycopg
from contextlib import closing
from datetime import datetime, timezone

RUN_NAME = "zhijuan-workflow-20260922"
# Local request-body limit: 200 MB (decimal), including inline image data.
MAX_BODY_BYTES = 200_000_000
MAX_OUTPUT_TOKENS = 4096
MAX_PLANNER_OUTPUT_TOKENS = 65536
MAX_STUDENT_AUTHOR_OUTPUT_TOKENS = 65536
MAX_TEMPLATE_PARSER_OUTPUT_TOKENS = 65536

ALLOWED_KEYS = {"model", "messages", "max_tokens", "stream", "temperature", "top_p",
                "response_format", "thinking", "reasoning_effort", "stop"}


RESERVE_CNY = 1


class _LedgerMissingError(RuntimeError):
    """Raised when a required ledger schema does not exist yet."""


def reserve(ledger) -> int:
    """Atomically record one request before any upstream I/O.

    Fail-closed bootstrap: a missing ledger schema is never silently re-created
    (that would reset historical usage). Provision the ledger explicitly at
    the expected database first; missing schema is a configuration error.
    """
    if not ledger.available():
        raise _LedgerMissingError(
            f"budget ledger does not exist: {ledger}; provision it explicitly before any upstream I/O")
    with closing(ledger.connect()) as db:
        db.execute("BEGIN")
        changed = db.execute("UPDATE budget SET calls=calls+1, reserved_cny=reserved_cny+%s WHERE name=%s",
                             (RESERVE_CNY, RUN_NAME)).rowcount
        if changed != 1:
            raise _LedgerMissingError('call ledger not provisioned')
        now = datetime.now(timezone.utc).isoformat()
        reservation_id = db.execute(
            "INSERT INTO reservations (name, created_at, updated_at, status, reserved_cny) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (RUN_NAME, now, now, "RESERVED", RESERVE_CNY)).fetchone()[0]
        db.execute("COMMIT")
    return reservation_id


def record_result(ledger, reservation_id: int, status: str, http_status: int | None = None,
                  response: bytes = b"") -> None:
    usage: dict = {}
    provider_model = provider_request_id = provider_error_code = provider_error_type = None
    content_json_valid = finish_reason = None
    result = {}
    if response:
        try:
            result = json.loads(response)
            if isinstance(result, dict) and status == "SUCCEEDED" and "provider_model" in result:
                usage = result.get("usage") if isinstance(result.get("usage"), dict) else {}
                provider_model = result.get("provider_model")
                provider_request_id = result.get("provider_request_id")
                content_json_valid = (1 if result.get("content_json_valid") is True else
                                      0 if result.get("content_json_valid") is False else None)
                finish_reason = result.get("finish_reason")
            elif isinstance(result, dict) and status == "SUCCEEDED":
                usage = result.get("usage") if isinstance(result.get("usage"), dict) else {}
                provider_model = result.get("model")
                provider_request_id = result.get("id")
                choices = result.get("choices") or []
                if choices:
                    finish_reason = str(choices[0].get("finish_reason", ""))[:40]
                    try:
                        json.loads(choices[0].get("message", {}).get("content", ""))
                        content_json_valid = 1
                    except (ValueError, TypeError):
                        content_json_valid = 0
            elif isinstance(result, dict):
                usage = result.get("usage") if isinstance(result.get("usage"), dict) else {}
                provider_model = result.get("provider_model")
                provider_request_id = result.get("provider_request_id")
                provider_error_code = result.get("provider_error_code")
                provider_error_type = result.get("provider_error_type")
                content_json_valid = result.get("content_json_valid")
                finish_reason = result.get("finish_reason")
        except (ValueError, AttributeError):
            pass
    def token(key: str) -> int | None:
        value = usage.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
    if status == "SUCCEEDED" and any(token(k) is None for k in (
        "prompt_tokens", "completion_tokens", "total_tokens")):
        status = "SUCCEEDED_USAGE_UNKNOWN"
    with closing(ledger.connect()) as db:
        db.execute("BEGIN")
        db.execute("""UPDATE reservations SET content_json_valid=%s, finish_reason=%s WHERE id=%s AND name=%s""",
                   (content_json_valid, finish_reason, reservation_id, RUN_NAME))
        db.execute("""UPDATE reservations SET updated_at=%s, status=%s, http_status=%s,
            prompt_tokens=%s, completion_tokens=%s, total_tokens=%s, provider_model=%s, provider_request_id=%s,
            provider_error_code=%s, provider_error_type=%s
            WHERE id=%s AND name=%s""", (
            datetime.now(timezone.utc).isoformat(), status, http_status,
            token("prompt_tokens"), token("completion_tokens"), token("total_tokens"),
            provider_model[:200] if isinstance(provider_model, str) else None,
            provider_request_id[:200] if isinstance(provider_request_id, str) else None,
            provider_error_code[:128] if isinstance(provider_error_code, str) else None,
            provider_error_type[:128] if isinstance(provider_error_type, str) else None,
            reservation_id, RUN_NAME))
        if isinstance(result, dict) and result.get('terminal_event'):
            try:
                from tools.live_budget_stream_receipts import write_terminal_observation
            except ModuleNotFoundError:
                from live_budget_stream_receipts import write_terminal_observation
            write_terminal_observation(db, reservation_id, result)
        db.execute("COMMIT")
