from tests.pg_ledger_fixture import new_ledger, provision_ledger, ledger_bytes, columns as pg_columns
import json
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing
from pathlib import Path

from tools.live_budget_ledger import RUN_NAME, record_result, reserve
from tools.live_budget_receipts import (
    ReceiptConflictError, ReceiptUnavailableError, bind_receipt, read_receipt, trusted_run_ref,
)
from tools.live_budget_status import BudgetStatusMixin


class Status(BudgetStatusMixin):
    def __init__(self, ledger, token='internal-token'):
        self.ledger, self.internal_token = ledger, token


def parser_body(ref='task-20261009-abc123', model='gpt-5.6-sol'):
    return {'model': model, 'messages': [
        {'role': 'system', 'content': f'Role: template_parser.\nRun-Ref: {ref}'},
        {'role': 'user', 'content': 'private source prompt'},
    ]}


class TrustedRunRefTests(unittest.TestCase):
    def test_only_parser_and_unique_system_markers_are_trusted(self):
        body = parser_body()
        self.assertEqual(trusted_run_ref(body), 'task-20261009-abc123')
        self.assertIsNone(trusted_run_ref({'model': 'gpt-5.6-sol', 'messages': [
            {'role': 'system', 'content': 'Role: author.\nRun-Ref: task-1'}]}))
        self.assertEqual(trusted_run_ref({'model': 'gpt-5.6-sol', 'messages': [
            {'role': 'system', 'content': 'Role: template_parser.'},
            {'role': 'system', 'content': 'Run-Ref: task-1'}]}), 'task-1')
        self.assertIsNone(trusted_run_ref({'model': 'gpt-5.6-sol', 'messages': [
            {'role': 'system', 'content': 'Role: template_parser.\nRun-Ref: task-1\nRun-Ref: task-2'}]}))
        self.assertIsNone(trusted_run_ref({'model': 'gpt-5.6-sol', 'messages': [
            {'role': 'system', 'content': 'Role: template_parser.'},
            {'role': 'user', 'content': 'Run-Ref: attacker-ref'}]}))
        self.assertIsNone(trusted_run_ref(parser_body('../unsafe')))


class BudgetReceiptTests(unittest.TestCase):
    def setUp(self):
        model = patch.dict('os.environ', {'ZHIJUAN_GPT_MODEL_ID':'gpt-5.6-sol'})
        model.start(); self.addCleanup(model.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = new_ledger()
        provision_ledger(self.ledger)
        self.status = Status(self.ledger)

    def test_bind_exact_reservation_and_read_public_usage_receipt(self):
        old_id = reserve(self.ledger)
        reservation_id = reserve(self.ledger)
        ref = 'task-20261009-abc123'
        self.assertEqual(bind_receipt(self.ledger, reservation_id, parser_body(ref)), ref)
        record_result(self.ledger, reservation_id, 'SUCCEEDED', 200, json.dumps({
            'id': 'provider-request-7', 'model': 'gpt-5.6-sol',
            'usage': {'prompt_tokens': 100, 'completion_tokens': 50, 'total_tokens': 150},
            'choices': [{'finish_reason': 'stop', 'message': {'content': '{"ok":true}'}}],
        }).encode())
        receipt = read_receipt(self.ledger, ref)
        self.assertEqual(receipt, {'task_ref': ref, 'role': 'template_parser', 'model': 'gpt-5.6-sol',
            'status': 'SUCCEEDED', 'usage': {'prompt_tokens': 100, 'completion_tokens': 50, 'total_tokens': 150},
            'usage_status': 'reported', 'finish_reason': 'stop', 'provider_request_id': 'provider-request-7',
            'provider_model': 'gpt-5.6-sol'})
        with closing(self.ledger.connect()) as db:
            row = db.execute('SELECT task_ref, role, request_model FROM reservations WHERE id=%s', (old_id,)).fetchone()
        self.assertEqual(row, (None, None, None))
        self.assertNotIn('private source prompt', json.dumps(receipt))

    def test_unknown_reservation_keeps_usage_unknown_not_zero(self):
        reservation_id = reserve(self.ledger)
        bind_receipt(self.ledger, reservation_id, parser_body())
        record_result(self.ledger, reservation_id, 'UNKNOWN')
        receipt = read_receipt(self.ledger, 'task-20261009-abc123')
        self.assertEqual(receipt['status'], 'UNKNOWN')
        self.assertIsNone(receipt['usage'])
        self.assertEqual(receipt['usage_status'], 'unknown')

    def test_known_output_failures_keep_complete_actual_token_usage(self):
        for index, status in enumerate(('INVALID_OUTPUT', 'TRUNCATED_OUTPUT')):
            with self.subTest(status=status):
                ref = f'task-failed-{index}'
                reservation_id = reserve(self.ledger)
                bind_receipt(self.ledger, reservation_id, parser_body(ref))
                result = {'usage': {'prompt_tokens': 12, 'completion_tokens': 8, 'total_tokens': 20},
                          'provider_model': 'gpt-5.6-sol', 'provider_request_id': f'req-{index}',
                          'finish_reason': 'length' if status == 'TRUNCATED_OUTPUT' else 'tool_calls'}
                record_result(self.ledger, reservation_id, status, 200, json.dumps(result).encode())
                receipt = read_receipt(self.ledger, ref)
                self.assertEqual(receipt['status'], status)
                self.assertEqual(receipt['usage'], {'prompt_tokens': 12, 'completion_tokens': 8, 'total_tokens': 20})
                self.assertEqual(receipt['usage_status'], 'reported')

    def test_partial_or_inconsistent_token_usage_is_unknown_not_zero(self):
        for index, usage in enumerate(({'prompt_tokens': 9},
                                       {'prompt_tokens': 5, 'completion_tokens': 7, 'total_tokens': 11})):
            with self.subTest(usage=usage):
                ref = f'task-unknown-{index}'
                reservation_id = reserve(self.ledger)
                bind_receipt(self.ledger, reservation_id, parser_body(ref))
                record_result(self.ledger, reservation_id, 'INVALID_OUTPUT', 200,
                              json.dumps({'usage': usage}).encode())
                receipt = read_receipt(self.ledger, ref)
                self.assertIsNone(receipt['usage'])
                self.assertEqual(receipt['usage_status'], 'unknown')

    def test_pre_dispatch_binding_failure_is_not_dispatched_without_usage(self):
        reservation_id = reserve(self.ledger)
        bind_receipt(self.ledger, reservation_id, parser_body())
        record_result(self.ledger, reservation_id, 'NOT_DISPATCHED', 503)
        receipt = read_receipt(self.ledger, 'task-20261009-abc123')
        self.assertEqual(receipt['status'], 'NOT_DISPATCHED')
        self.assertIsNone(receipt['usage'])
        self.assertEqual(receipt['usage_status'], 'unknown')

    def test_receipt_endpoint_auth_exact_lookup_and_no_latest_fallback(self):
        status, _ = self.status.receipt('Bearer wrong', 'missing-ref')
        self.assertEqual(status, 401)
        reservation_id = reserve(self.ledger)
        bind_receipt(self.ledger, reservation_id, parser_body())
        record_result(self.ledger, reservation_id, 'UNKNOWN')
        self.assertEqual(self.status.receipt('Bearer internal-token', 'missing-ref')[0], 404)
        self.assertEqual(self.status.receipt('Bearer internal-token', 'task-20261009-abc123')[0], 200)

    def test_duplicate_task_refs_are_conflicts(self):
        reservation_id = reserve(self.ledger)
        bind_receipt(self.ledger, reservation_id, parser_body())
        record_result(self.ledger, reservation_id, 'UNKNOWN')
        with self.assertRaises(ReceiptConflictError):
            bind_receipt(self.ledger, reserve(self.ledger), parser_body())
        with closing(self.ledger.connect()) as db:
            db.execute("ALTER TABLE reservations DROP CONSTRAINT reservations_task_ref_key")
            db.execute("INSERT INTO reservations (name,created_at,updated_at,status,reserved_cny,task_ref,role,request_model) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (RUN_NAME, 'now', 'now', 'UNKNOWN', 1, 'task-20261009-abc123', 'template_parser', 'gpt-5.6-sol'))
        self.assertEqual(self.status.receipt('Bearer internal-token', 'task-20261009-abc123')[0], 409)

    def test_read_is_fail_closed_for_missing_ledger_or_schema_and_does_not_migrate(self):
        missing = new_ledger()
        with self.assertRaises(ReceiptUnavailableError):
            read_receipt(missing, 'task-1')
        self.assertFalse(missing.available())
        with self.ledger.connect() as db:
            for column in ('task_ref', 'role', 'request_model'):
                db.execute('ALTER TABLE reservations DROP COLUMN ' + column)
        with self.assertRaises(ReceiptUnavailableError):
            read_receipt(self.ledger, 'task-1')
        with closing(self.ledger.connect()) as db:
            columns = pg_columns(db, "reservations")
        self.assertTrue({'task_ref', 'role', 'request_model'}.isdisjoint(columns))
        self.assertEqual(self.status.receipt('Bearer internal-token', 'task-1')[0], 503)


if __name__ == '__main__':
    unittest.main()
