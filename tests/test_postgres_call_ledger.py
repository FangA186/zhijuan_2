"""Real PostgreSQL integration tests in disposable schemas; never calls a model."""
import json
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import unittest
import uuid
import psycopg
from psycopg import sql
from tools.live_budget_database import PgLedger
from tools.live_budget_ledger import reserve, record_result, _LedgerMissingError
from tools.live_budget_receipts import bind_receipt, read_receipt, ReceiptConflictError
from tools.live_budget_admission import transition
from tools.live_budget_evidence import build_dispatch_evidence, read_negative_admissions
from tools.live_budget_proxy import BudgetProxy
from tools.live_budget_stream_receipts import write_terminal_observation


def request(ref):
    return {'model': 'deepseek-flash', 'instructions': 'Role: template_parser.\nRun-Ref: '+ref,
            'input': [{'role': 'user', 'content': [{'type': 'input_text', 'text': 'test'}]}]}


class PostgresCallLedgerTests(unittest.TestCase):
    def setUp(self):
        dsn = os.environ['DATABASE_URL']
        self.schema = 'ledger_test_' + uuid.uuid4().hex
        self.ledger = PgLedger(dsn, self.schema)
        migration = Path('database/012_model_call_ledger.sql').read_text().replace('model_call_ledger', self.schema)
        with psycopg.connect(dsn) as db:
            db.execute(migration)
        self.proxy = BudgetProxy(self.ledger, 'test-token', 'test-key', forward=lambda *_: self.fail('external call'))

    def tearDown(self):
        with psycopg.connect(self.ledger.dsn) as db:
            db.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(self.schema)))

    def scalar(self, query):
        with self.ledger.connect(readonly=True) as db:
            return db.execute(query).fetchone()[0]

    def bound(self, ref='new-task'):
        rid = reserve(self.ledger)
        bind_receipt(self.ledger, rid, request(ref))
        return rid

    def test_reserve_concurrent_atomic(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(lambda _: reserve(self.ledger), range(24)))
        self.assertEqual(len(set(ids)), 24)
        self.assertEqual(self.scalar('SELECT calls FROM budget'), 24)
        self.assertEqual(self.scalar('SELECT count(*) FROM reservations'), 24)

    def test_receipt_terminal_usage_roundtrip(self):
        rid = self.bound()
        record_result(self.ledger, rid, 'SUCCEEDED', 200, json.dumps({
            'provider_model': 'deepseek-flash', 'provider_request_id': 'test-request',
            'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5},
            'terminal_event': 'response.completed', 'finish_reason': 'completed'}).encode())
        receipt = read_receipt(self.ledger, 'new-task')
        self.assertEqual(receipt['usage']['total_tokens'], 5)
        self.assertEqual(receipt['execution_status'], 'COMPLETED')
        self.assertEqual(receipt['status'], 'SUCCEEDED')

    def test_unknown_usage_preserved(self):
        rid = self.bound()
        record_result(self.ledger, rid, 'SUCCEEDED', 200)
        r = read_receipt(self.ledger, 'new-task')
        self.assertEqual(r['status'], 'SUCCEEDED_USAGE_UNKNOWN')
        self.assertIsNone(r['usage'])

    def test_duplicate_receipt_rejected(self):
        self.bound()
        with self.assertRaises(ReceiptConflictError):
            bind_receipt(self.ledger, reserve(self.ledger), request('new-task'))

    def test_bind_idempotent(self):
        rid = self.bound()
        self.assertEqual(bind_receipt(self.ledger, rid, request('new-task')), 'new-task')

    def test_admission_concurrent_one_winner(self):
        def claim(_):
            try:
                transition(self.ledger, 'same-ref', role='template_parser', model='deepseek-flash', raw=b'test', state='CLAIMED')
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(claim, range(8))), 1)
        self.assertEqual(build_dispatch_evidence(self.ledger, 'same-ref')['verdict'], 'ADMISSION_CONFLICT')

    def test_negative_proof_and_missing_history(self):
        self.assertEqual(build_dispatch_evidence(self.ledger, 'historical-missing')['verdict'], 'NO_ADMISSION_PROOF')
        transition(self.ledger, 'reject', role='template_parser', model='deepseek-flash', raw=b't', state='CLAIMED')
        transition(self.ledger, 'reject', state='REJECTED', reason='invalid', http_status=400)
        self.assertEqual(build_dispatch_evidence(self.ledger, 'reject')['verdict'], 'NEVER_DISPATCHED')
        self.assertEqual(len(read_negative_admissions(self.ledger)), 1)

    def test_unbound_row_blocks_negative_proof(self):
        transition(self.ledger, 'reject', role='template_parser', model='deepseek-flash', raw=b't', state='CLAIMED')
        transition(self.ledger, 'reject', state='REJECTED', reason='invalid', http_status=400)
        reserve(self.ledger)
        self.assertEqual(build_dispatch_evidence(self.ledger, 'reject')['verdict'], 'AMBIGUOUS_ROWS_PRESENT')

    def test_missing_schema_no_auto_creation(self):
        missing = PgLedger(self.ledger.dsn, 'ledger_absent_' + uuid.uuid4().hex)
        with self.assertRaises(_LedgerMissingError):
            reserve(missing)
        proxy = BudgetProxy(missing, 'test-token', 'test-key')
        self.assertEqual(proxy.budget_status('Bearer test-token')[0], 503)
        self.assertFalse(missing.available())

    def test_budget_auth_and_readonly(self):
        self.assertEqual(self.proxy.budget_status('bad')[0], 401)
        self.assertEqual(self.proxy.budget_status('Bearer test-token')[0], 200)
        self.assertEqual(self.scalar('SELECT calls FROM budget'), 0)
        with self.assertRaises(psycopg.errors.ReadOnlySqlTransaction):
            with self.ledger.connect(readonly=True) as db:
                db.execute('UPDATE budget SET calls=99')

    def test_restart_retains_rows(self):
        self.bound()
        other = PgLedger(self.ledger.dsn, self.schema)
        self.assertEqual(read_receipt(other, 'new-task')['status'], 'RESERVED')
        self.assertEqual(read_receipt(other, 'old-missing'), None)

    def test_result_transaction_rolls_back_on_terminal_conflict(self):
        rid = self.bound()
        record_result(self.ledger, rid, 'UNKNOWN', 200, json.dumps({'terminal_event': 'response.completed'}).encode())
        with self.assertRaises(ValueError):
            record_result(self.ledger, rid, 'UPSTREAM_ERROR', 500, json.dumps({'terminal_event': 'response.failed'}).encode())
        self.assertEqual(read_receipt(self.ledger, 'new-task')['status'], 'UNKNOWN')


if __name__ == '__main__':
    unittest.main()
