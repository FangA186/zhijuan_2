"""Bind and expose private, task-addressed provider usage receipts."""
from __future__ import annotations

import re
import psycopg
from tools.live_budget_database import columns as db_columns, tables as db_tables
from contextlib import closing
from pathlib import Path

try:
    from tools.live_budget_responses import declared_role, model_allowed_for_role, trusted_run_ref as responses_run_ref
    from tools.live_budget_ledger import RUN_NAME
except ModuleNotFoundError:
    from live_budget_responses import declared_role, model_allowed_for_role, trusted_run_ref as responses_run_ref
    from live_budget_ledger import RUN_NAME

TASK_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}\Z")
RECEIPT_COLUMNS = {"task_ref", "role", "request_model"}
USAGE_COLUMNS = ("prompt_tokens", "completion_tokens", "total_tokens")
KNOWN_STATUSES = {"RESERVED", "UNKNOWN", "SUCCEEDED", "SUCCEEDED_USAGE_UNKNOWN", "UPSTREAM_ERROR",
                  "INVALID_OUTPUT", "TRUNCATED_OUTPUT", "NOT_DISPATCHED"}


class ReceiptUnavailableError(RuntimeError):
    """The existing ledger or receipt schema cannot safely answer the query."""


class ReceiptConflictError(RuntimeError):
    """More than one reservation is bound to the requested task reference."""


def _receipt_model_allowed(model: str, role: str) -> bool:
    return model_allowed_for_role(model, role) or model == "deepseek-flash" or (
        model == "deepseek-v4-pro" and role in {"student_author", "planner", "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind"})


def trusted_run_ref(body: dict) -> str | None:
    """Read the server-injected run reference from Responses instructions."""
    return responses_run_ref(body) if isinstance(body, dict) else None


def bind_receipt(ledger, reservation_id: int, body: dict) -> str | None:
    """Bind a validated parser request to the exact reservation before upstream I/O."""
    if not isinstance(body, dict):
        return None
    role = declared_role(body)
    if role not in {"student_author", "planner", "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind"}:
        return None
    task_ref = trusted_run_ref(body)
    model = body.get("model")
    if task_ref is None or not isinstance(model, str) or not model_allowed_for_role(model, role):
        raise ValueError("template parser receipt requires one safe Run-Ref and allowed model")
    inputs = body.get('input')
    image_count = sum(1 for item in inputs if isinstance(item, dict)
        for part in (item.get('content') or []) if isinstance(part, dict) and part.get('type') == 'input_image') \
        if isinstance(inputs, list) else 0
    if not ledger.available():
        raise ReceiptUnavailableError("budget ledger unavailable")
    try:
        with closing(ledger.connect()) as db:
            db.execute("BEGIN")
            db.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))', (task_ref,))
            row = db.execute("SELECT task_ref, role, request_model FROM reservations WHERE id=%s AND name=%s FOR UPDATE",
                             (reservation_id, RUN_NAME)).fetchone()
            if row is None:
                raise ReceiptUnavailableError("reservation unavailable")
            duplicate = db.execute("SELECT 1 FROM reservations WHERE task_ref=%s AND id<>%s LIMIT 1",
                                   (task_ref, reservation_id)).fetchone()
            if duplicate:
                raise ReceiptConflictError("task reference is already bound")
            if row == (task_ref, role, model):
                recorded = db.execute('SELECT request_image_count FROM reservations WHERE id=%s',
                    (reservation_id,)).fetchone()[0]
                if recorded is not None and recorded != image_count:
                    raise ReceiptConflictError('request image count changed')
                db.execute("COMMIT")
                return task_ref
            if any(value is not None for value in row):
                raise ReceiptConflictError("reservation already has a receipt binding")
            changed = db.execute("UPDATE reservations SET task_ref=%s, role=%s, request_model=%s, request_image_count=%s "
                                 "WHERE id=%s AND name=%s AND task_ref IS NULL AND role IS NULL AND request_model IS NULL",
                                 (task_ref, role, model, image_count, reservation_id, RUN_NAME)).rowcount
            if changed != 1:
                raise ReceiptConflictError("reservation binding changed concurrently")
            db.execute("COMMIT")
            return task_ref
    except (ReceiptUnavailableError, ReceiptConflictError, ValueError):
        raise
    except psycopg.Error as exc:
        raise ReceiptUnavailableError("budget receipt ledger unavailable") from exc


def _read_only(ledger):
    if not ledger.available():
        raise ReceiptUnavailableError("budget ledger unavailable")
    try:
        return ledger.connect(readonly=True)
    except psycopg.Error as exc:
        raise ReceiptUnavailableError("budget ledger unavailable") from exc


def read_receipt(ledger, task_ref: str) -> dict | None:
    """Read one exact reservation without creating, migrating, or changing the ledger."""
    if not isinstance(task_ref, str) or not TASK_REF.fullmatch(task_ref):
        raise ValueError("invalid task_ref")
    with closing(_read_only(ledger)) as db:
        try:
            columns = db_columns(db, "reservations")
            required = RECEIPT_COLUMNS | set(USAGE_COLUMNS) | {
                "name", "status", "finish_reason", "provider_request_id", "provider_model"}
            if not required.issubset(columns):
                raise ReceiptUnavailableError("receipt schema unavailable")
            rows = db.execute("SELECT name, task_ref, role, request_model, status, prompt_tokens, "
                "completion_tokens, total_tokens, finish_reason, provider_request_id, provider_model "
                "FROM reservations WHERE task_ref=%s", (task_ref,)).fetchall()
            try:
                from tools.live_budget_stream_receipts import read_terminal_observation
            except ModuleNotFoundError:
                from live_budget_stream_receipts import read_terminal_observation
            ids = db.execute('SELECT id FROM reservations WHERE task_ref=%s',(task_ref,)).fetchall()
            terminal = read_terminal_observation(db, ids[0][0]) if len(ids) == 1 else {}
        except psycopg.Error as exc:
            raise ReceiptUnavailableError("receipt schema unavailable") from exc
    if not rows:
        return None
    if len(rows) != 1:
        raise ReceiptConflictError("ambiguous task receipt")
    (run_name, found_ref, role, model, status, *rest) = rows[0]
    prompt, completion, total, finish, request_id, provider_model = rest
    if run_name != RUN_NAME or found_ref != task_ref or role not in {"student_author", "planner", "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind"} or \
            not isinstance(model, str) or not _receipt_model_allowed(model, role):
        raise ReceiptUnavailableError("receipt binding invalid")
    if status not in KNOWN_STATUSES:
        raise ReceiptUnavailableError("receipt status invalid")
    usage = None
    tokens = (prompt, completion, total)
    if all(isinstance(value, int) and not isinstance(value, bool) and value >= 0 for value in tokens) and \
            prompt + completion == total:
        usage = dict(zip(USAGE_COLUMNS, tokens))
    return {**terminal, "task_ref": task_ref, "role": role, "model": model, "status": status, "usage": usage,
            "usage_status": "reported" if usage is not None else "unknown",
            "finish_reason": finish[:40] if isinstance(finish, str) else None,
            "provider_request_id": request_id[:200] if isinstance(request_id, str) else None,
            "provider_model": provider_model[:200] if isinstance(provider_model, str) else None}
