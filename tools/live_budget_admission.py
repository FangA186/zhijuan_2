"""Durable one-attempt fences. Only authenticated proxy code may write this table.

PostgreSQL durability is the trust boundary, not a tamper-proof audit log. Operators
with database write access can alter it; absence never proves non-dispatch.
"""
import hashlib
import psycopg
from tools.live_budget_database import columns as db_columns, tables as db_tables
import uuid
from contextlib import closing
from datetime import datetime, timezone

VERSION = 'admission-fence-v1'


def transition(ledger, task_ref, *, role=None, model=None, raw=None, state=None,
               reason=None, http_status=None, coverage_started_at=None):
    """Serialize claims, rejection and dispatch intent in the money ledger."""
    if not ledger.available():
        raise RuntimeError('admission ledger missing')
    with closing(ledger.connect()) as db:
        db.execute('BEGIN')
        db.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))', (task_ref,))
        row = db.execute('SELECT state FROM admission_fences WHERE task_ref=%s', (task_ref,)).fetchone()
        if state == 'CLAIMED':
            if row:
                db.execute("UPDATE admission_fences SET state='CONFLICT' WHERE task_ref=%s", (task_ref,))
                db.execute('COMMIT')
                raise ValueError('admission reference reused')
            # A historical bound receipt must never gain a new negative fence.
            columns = db_columns(db, 'reservations')
            if 'task_ref' in columns and db.execute(
                    'SELECT 1 FROM reservations WHERE task_ref=%s', (task_ref,)).fetchone():
                raise ValueError('historical reference reused')
            db.execute('INSERT INTO admission_fences VALUES (%s, %s, %s, %s, %s, %s, NULL, NULL, %s, %s)',
                       (task_ref, uuid.uuid4().hex, role, model, hashlib.sha256(raw).hexdigest(),
                        state, datetime.now(timezone.utc).isoformat(), coverage_started_at or datetime.now(timezone.utc).isoformat()))
        else:
            if row != ('CLAIMED',):
                raise ValueError('admission fence not exclusively claimed')
            db.execute('UPDATE admission_fences SET state=%s, reason=%s, http_status=%s WHERE task_ref=%s',
                       (state, reason, http_status, task_ref))
        db.execute('COMMIT')
