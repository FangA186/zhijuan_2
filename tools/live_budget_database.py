"""PostgreSQL-only call ledger; schema provisioning is an explicit deployment step."""
from dataclasses import dataclass, field
import os
import re
import psycopg
from psycopg import sql


@dataclass(frozen=True)
class PgLedger:
    dsn: str = field(repr=False)
    schema: str = 'model_call_ledger'

    def __post_init__(self):
        if not re.fullmatch(r'[a-z_][a-z0-9_]{0,62}', self.schema):
            raise ValueError('invalid ledger schema')

    def connect(self, *, readonly=False):
        db = psycopg.connect(self.dsn, connect_timeout=5, autocommit=True)
        try:
            db.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(self.schema)))
            db.execute("SET statement_timeout = '15s'")
            db.execute("SET lock_timeout = '10s'")
            if readonly:
                db.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
            return db
        except Exception:
            db.close()
            raise

    def available(self):
        try:
            with self.connect(readonly=True) as db:
                for table in ('budget', 'reservations', 'admission_fences', 'provider_terminal_observations'):
                    if db.execute('SELECT to_regclass(%s)', (self.schema + '.' + table,)).fetchone()[0] is None:
                        return False
                return db.execute('SELECT 1 FROM budget LIMIT 1').fetchone() is not None
        except psycopg.Error:
            return False


def configured_ledger():
    dsn = os.environ.get('ZHIJUAN_BUDGET_DATABASE_URL') or os.environ.get('DATABASE_URL')
    if not dsn:
        raise RuntimeError('PostgreSQL call ledger is not configured')
    return PgLedger(dsn)


def columns(db, table):
    return {r[0] for r in db.execute(
        'SELECT column_name FROM information_schema.columns WHERE table_schema=current_schema() AND table_name=%s',
        (table,))}


def tables(db):
    return {r[0] for r in db.execute(
        'SELECT table_name FROM information_schema.tables WHERE table_schema=current_schema()')}
