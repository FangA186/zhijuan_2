"""Read authoritative explicit admission fences; absence is never proof."""
from __future__ import annotations
import re
import psycopg
from tools.live_budget_database import columns as db_columns, tables as db_tables
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
try:
    from tools.live_budget_admission import VERSION
    from tools.live_budget_responses import declared_role, trusted_run_ref
except ModuleNotFoundError:
    from live_budget_admission import VERSION
    from live_budget_responses import declared_role, trusted_run_ref

TASK_REF = re.compile(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,159}\Z')


class EvidenceUnavailableError(RuntimeError):
    """No safe snapshot can be read."""


def admission_context(body):
    try:
        role, ref = declared_role(body), trusted_run_ref(body)
        model = body.get('model')
        if not isinstance(ref, str) or not TASK_REF.fullmatch(ref):
            ref = None
        return ref, role, model if isinstance(model, str) else None
    except Exception:
        return None, None, None


def _connect_read_only(path):
    return path.connect(readonly=True)


def _validate_since(since):
    if since is None or since == '':
        return
    try:
        if isinstance(since, bool):
            raise ValueError()
        if isinstance(since, (int, float)):
            datetime.fromtimestamp(since, timezone.utc)
        else:
            datetime.fromisoformat(since)
    except (ValueError, TypeError, OverflowError, OSError) as exc:
        raise ValueError('invalid since') from exc


def build_dispatch_evidence(ledger, task_ref, since=None):
    if not isinstance(task_ref, str) or not TASK_REF.fullmatch(task_ref):
        raise ValueError('invalid task_ref')
    _validate_since(since)
    result = dict(task_ref=task_ref, since=since, proof_version=VERSION,
                  checked_at=datetime.now(timezone.utc).isoformat(), ledger=None,
                  bound_receipts=[], ambiguous_unbound=[], negative_admissions=[],
                  verdict='NO_ADMISSION_PROOF')
    if not ledger.available():
        result['verdict'] = 'LEDGER_UNAVAILABLE'
        return result
    try:
        with closing(_connect_read_only(ledger)) as db:
            tables = db_tables(db)
            if 'admission_fences' not in tables:
                return result
            from psycopg.rows import dict_row
            db.row_factory = dict_row
            row = db.execute('SELECT * FROM admission_fences WHERE task_ref=%s', (task_ref,)).fetchone()
            if row is None:
                return result
            fence = dict(row)
            result.update({k: fence[k] for k in ('fence_id', 'request_sha256', 'role', 'model',
                                                                'coverage_started_at', 'reason', 'http_status')})
            bound = db.execute('SELECT id, status FROM reservations WHERE task_ref=%s', (task_ref,)).fetchall()
            # Unbound rows remain an attribution gap, including unknown usage.
            unbound = db.execute('SELECT id, status FROM reservations WHERE task_ref IS NULL').fetchall()
            result['bound_receipts'] = [dict(r) for r in bound]
            result['ambiguous_unbound'] = [dict(r) for r in unbound]
            if bound or unbound:
                result['verdict'] = 'BOUND_RECEIPT_EXISTS' if bound else 'AMBIGUOUS_ROWS_PRESENT'
            elif fence['state'] != 'REJECTED':
                result['verdict'] = 'ADMISSION_' + fence['state']
            elif not fence['reason'] or fence['http_status'] not in (400, 413, 503):
                result['verdict'] = 'INVALID_ADMISSION_PROOF'
            else:
                # No count-based deletion inference. The explicit fence is proof.
                result['negative_admissions'] = [dict(fence, kind='NOT_DISPATCHED')]
                result['verdict'] = 'NEVER_DISPATCHED'
    except psycopg.Error as exc:
        raise EvidenceUnavailableError('admission snapshot unavailable') from exc
    return result


def read_negative_admissions(ledger, task_ref=None, limit=100):
    if task_ref is not None and not TASK_REF.fullmatch(task_ref):
        raise ValueError('invalid task_ref')
    if not ledger.available():
        return []
    try:
        with closing(_connect_read_only(ledger)) as db:
            if 'admission_fences' not in db_tables(db):
                return []
            from psycopg.rows import dict_row
            db.row_factory = dict_row
            query = "SELECT * FROM admission_fences WHERE state='REJECTED'"
            args = []
            if task_ref is not None:
                query += ' AND task_ref=%s'
                args.append(task_ref)
            query += ' ORDER BY created_at DESC LIMIT %s'
            args.append(max(1, min(int(limit), 500)))
            return [dict(r, kind='NOT_DISPATCHED') for r in db.execute(query, args)]
    except psycopg.Error as exc:
        raise EvidenceUnavailableError('admission snapshot unavailable') from exc
