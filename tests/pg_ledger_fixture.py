"""Disposable PostgreSQL schemas for the proxy contract suite (no provider I/O)."""
import atexit
import json
import os
from pathlib import Path
import uuid
import psycopg
from psycopg import sql
from tools.live_budget_database import PgLedger, columns

_created = []


def new_ledger():
    ledger = PgLedger(os.environ['DATABASE_URL'], 'ledger_test_' + uuid.uuid4().hex)
    _created.append(ledger)
    return ledger


def provision_ledger(ledger):
    migration = Path('database/012_model_call_ledger.sql').read_text().replace('model_call_ledger', ledger.schema)
    with psycopg.connect(ledger.dsn) as db:
        db.execute(migration)


def ledger_bytes(ledger):
    with ledger.connect(readonly=True) as db:
        return json.dumps({table: db.execute(sql.SQL('SELECT * FROM {}').format(sql.Identifier(table))).fetchall()
                          for table in ['budget', 'reservations', 'admission_fences', 'provider_terminal_observations']}).encode()


@atexit.register
def cleanup():
    for ledger in _created:
        with psycopg.connect(ledger.dsn) as db:
            db.execute(sql.SQL('DROP SCHEMA IF EXISTS {} CASCADE').format(sql.Identifier(ledger.schema)))
