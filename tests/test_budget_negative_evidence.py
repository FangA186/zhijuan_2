"""Proof reads never turn missing ledger rows or old rejection logs into certainty."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from tools.live_budget_admission import transition
from tools.live_budget_evidence import (admission_context, build_dispatch_evidence,
                                        read_negative_admissions)
from tools.live_budget_proxy import BudgetProxy

REF = 'workbench-structure-job-9'
BODY = dict(model='gpt-5.6-sol', instructions='Role: template_semantic_rebind.\nRun-Ref: ' + REF,
            input='fixture')


class NegativeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = Path(self.tmp.name) / 'accounting.sqlite'
        with closing(sqlite3.connect(self.ledger, isolation_level=None)) as db:
            db.execute('CREATE TABLE reservations (id INTEGER PRIMARY KEY, task_ref TEXT, status TEXT)')
            db.execute('CREATE TABLE budget (calls INTEGER)')
            db.execute('INSERT INTO budget VALUES (0)')
        self.proxy = BudgetProxy(self.ledger, 'tok', 'fixture')
        self.raw = json.dumps(BODY).encode()

    def reject(self):
        with patch('tools.live_budget_proxy.prepare_request', side_effect=RuntimeError('schema')):
            self.assertEqual(self.proxy.prepare('/responses', 'Bearer tok', self.raw)[0], 503)

    def test_rejection_roundtrip_is_bound_and_has_durable_request_identity(self):
        self.reject()
        row = read_negative_admissions(self.ledger, REF)[0]
        self.assertEqual((row['task_ref'], row['role'], row['model']),
                         (REF, 'template_semantic_rebind', 'gpt-5.6-sol'))
        self.assertEqual(row['state'], 'REJECTED')
        self.assertTrue(row['created_at'])
        self.assertTrue(row['coverage_started_at'])
        self.assertEqual(len(row['request_sha256']), 64)
        with closing(sqlite3.connect(self.ledger)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM reservations').fetchone()[0], 0)

    def test_context_garbage_and_system_only_reference(self):
        self.assertEqual(admission_context(BODY), (REF, 'template_semantic_rebind', 'gpt-5.6-sol'))
        self.assertEqual(admission_context(None), (None, None, None))
        self.assertEqual(admission_context({'model': 'm'}), (None, None, 'm'))
        self.assertIsNone(admission_context(dict(BODY, instructions='Role: template_semantic_rebind.',
                                               input='Run-Ref: attacker'))[0])

    def test_clean_ledger_and_equal_counts_do_not_prove_absence(self):
        evidence = build_dispatch_evidence(self.ledger, REF)
        self.assertEqual(evidence['verdict'], 'NO_ADMISSION_PROOF')
        self.assertIsNone(evidence['ledger'])

    def test_legacy_negative_database_is_not_promoted_to_proof(self):
        legacy = self.ledger.parent / 'negative-admissions.sqlite'
        with closing(sqlite3.connect(legacy, isolation_level=None)) as db:
            db.execute('CREATE TABLE negative_admissions (task_ref TEXT, kind TEXT)')
            db.execute('INSERT INTO negative_admissions VALUES (?, ?)', (REF, 'NOT_DISPATCHED'))
        self.assertEqual(build_dispatch_evidence(self.ledger, REF)['verdict'], 'NO_ADMISSION_PROOF')

    def test_ambiguous_unbound_rows_cannot_be_excluded_with_since(self):
        self.reject()
        with closing(sqlite3.connect(self.ledger, isolation_level=None)) as db:
            db.execute("INSERT INTO reservations VALUES (1, NULL, 'SUCCEEDED')")
        for since in (None, '2000-01-01T00:00:00+00:00', '2999-01-01T00:00:00+00:00'):
            evidence = build_dispatch_evidence(self.ledger, REF, since)
            self.assertEqual(evidence['verdict'], 'AMBIGUOUS_ROWS_PRESENT')
            self.assertEqual(evidence['ambiguous_unbound'][0]['id'], 1)

    def test_positive_receipt_and_missing_storage_block_proof(self):
        self.reject()
        with closing(sqlite3.connect(self.ledger, isolation_level=None)) as db:
            db.execute("INSERT INTO reservations VALUES (1, ?, 'UNKNOWN')", (REF,))
        self.assertEqual(build_dispatch_evidence(self.ledger, REF)['verdict'], 'BOUND_RECEIPT_EXISTS')
        missing = self.ledger.parent / 'missing.sqlite'
        self.assertEqual(build_dispatch_evidence(missing, REF)['verdict'], 'LEDGER_UNAVAILABLE')
        self.assertFalse(missing.exists())
        with self.assertRaises(ValueError):
            build_dispatch_evidence(self.ledger, 'bad ref!')
        with self.assertRaises(ValueError):
            build_dispatch_evidence(self.ledger, REF, 'not-a-time')

    def test_unauthorized_input_cannot_create_task_proof(self):
        self.assertEqual(self.proxy.prepare('/responses', 'Bearer wrong', self.raw)[0], 401)
        self.assertEqual(read_negative_admissions(self.ledger), [])
        self.assertEqual(build_dispatch_evidence(self.ledger, REF)['verdict'], 'NO_ADMISSION_PROOF')

    def test_successful_preflight_is_claimed_and_never_negative(self):
        with patch('tools.live_budget_proxy.prepare_request', return_value=dict(BODY)):
            self.assertEqual(self.proxy.prepare('/responses', 'Bearer tok', self.raw)[0], 200)
        self.assertEqual(read_negative_admissions(self.ledger), [])
        self.assertEqual(build_dispatch_evidence(self.ledger, REF)['verdict'], 'ADMISSION_CLAIMED')

    def test_internal_endpoints_require_auth_and_validate_queries(self):
        self.reject()
        self.assertEqual(self.proxy.dispatch_evidence('Bearer wrong', REF, None)[0], 401)
        self.proxy.internal_token = ''
        self.assertEqual(self.proxy.dispatch_evidence('Bearer tok', REF, None)[0], 503)
        self.proxy.internal_token = 'tok'
        status, payload = self.proxy.dispatch_evidence('Bearer tok', REF, None)
        self.assertEqual((status, json.loads(payload)['verdict']), (200, 'NEVER_DISPATCHED'))
        status, payload = self.proxy.negative_admissions('Bearer tok', REF, None)
        self.assertEqual((status, json.loads(payload)[0]['task_ref']), (200, REF))
        self.assertEqual(self.proxy.dispatch_evidence('Bearer tok', 'bad ref!', None)[0], 400)

    def test_empty_non_migrated_reservations_allow_explicit_fence_only(self):
        with closing(sqlite3.connect(self.ledger, isolation_level=None)) as db:
            db.execute('ALTER TABLE reservations RENAME COLUMN task_ref TO legacy_ref')
        self.reject()
        self.assertEqual(build_dispatch_evidence(self.ledger, REF)['verdict'], 'NEVER_DISPATCHED')
        with closing(sqlite3.connect(self.ledger, isolation_level=None)) as db:
            db.execute("INSERT INTO reservations VALUES (1, NULL, 'UNKNOWN')")
        self.assertEqual(build_dispatch_evidence(self.ledger, REF)['verdict'], 'LEDGER_INCOMPLETE')
