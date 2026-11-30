"""Hostile or incomplete negative claims never replace unknown upstream state."""
import copy
import unittest
from types import SimpleNamespace
from tests.test_budget_receipt_never_dispatched import _attestation, _Http, TASK_REF
from services.hermes_adapter.budget_receipt import attach_budget_receipt
from reference_code.adapter_contract import RunResult


class BudgetFenceBoundaries(unittest.TestCase):
    def setUp(self):
        self.request = SimpleNamespace(task_ref=TASK_REF, role='template_semantic_rebind', model_id='gpt-5.6-sol')
        self.settings = SimpleNamespace(budget_proxy_token='offline', budget_internal_url='http://budget.local')
        self.result = RunResult('FAILED', None, (), {}, 'HERMES_RECONCILED_TERMINAL')

    def attach(self, evidence, receipt_status=404):
        return attach_budget_receipt(self.request, self.result, settings=self.settings,
                                     http_get=_Http(receipt_status, evidence), since="2026-10-20T02:00:00+00:00")

    def test_absence_and_historical_integrity_only_are_not_proof(self):
        legacy = {'task_ref': TASK_REF, 'since': None, 'verdict': 'NEVER_DISPATCHED',
                  'ledger': {'append_only_integrity': True}, 'negative_admissions': [],
                  'bound_receipts': [], 'ambiguous_unbound': []}
        self.assertEqual(self.attach(legacy).status, 'UNKNOWN')
        self.assertEqual(self.attach(_attestation('NO_ADMISSION_PROOF')).status, 'UNKNOWN')

    def test_cross_task_role_model_fence_and_duplicate_rejections_are_unknown(self):
        for key, value in [('task_ref', 'other'), ('role', 'author'), ('model', 'other'),
                           ('fence_id', 'other'), ('request_sha256', 'b' * 64),
                           ('state', 'DISPATCHING'), ('created_at', None),
                           ('reason', ''), ('http_status', True)]:
            payload = _attestation('NEVER_DISPATCHED')
            payload['negative_admissions'][0][key] = value
            with self.subTest(key=key):
                self.assertEqual(self.attach(payload).status, 'UNKNOWN')
        payload = _attestation('NEVER_DISPATCHED')
        payload['negative_admissions'] *= 2
        self.assertEqual(self.attach(payload).status, 'UNKNOWN')

    def test_receipt_error_or_mismatched_receipt_cannot_be_overridden(self):
        for status in (200, 401, 500, 503):
            with self.subTest(status=status):
                self.assertEqual(self.attach(_attestation('NEVER_DISPATCHED'), status).status, 'UNKNOWN')

    def test_conflicting_or_ambiguous_receipts_override_negative_verdict(self):
        for key in ('bound_receipts', 'ambiguous_unbound'):
            payload = _attestation('NEVER_DISPATCHED')
            payload[key] = [{'id': 1}]
            self.assertEqual(self.attach(payload).status, 'UNKNOWN')

    def test_mechanism_coverage_and_since_prevent_historical_replay(self):
        payload = _attestation('NEVER_DISPATCHED')
        for since in (None, 'invalid', '2026-10-19T00:00:00+00:00', '2026-10-20T04:00:00+00:00'):
            result = attach_budget_receipt(self.request, self.result, settings=self.settings,
                http_get=_Http(evidence=payload), since=since)
            self.assertEqual(result.status, 'UNKNOWN')
        payload['negative_admissions'][0]['coverage_started_at'] = '2026-10-19T00:00:00+00:00'
        self.assertEqual(self.attach(payload).status, 'UNKNOWN')


if __name__ == '__main__':
    unittest.main()
