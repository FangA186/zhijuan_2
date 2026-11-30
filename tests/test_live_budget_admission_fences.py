from tests.pg_ledger_fixture import new_ledger, provision_ledger, ledger_bytes, columns as pg_columns
"""Offline proxy boundary tests; no provider I/O or production ledger writes."""
import json
import tempfile
import unittest
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch
from tools.live_budget_proxy import BudgetProxy
from tools.live_budget_admission import transition
from tools.live_budget_evidence import build_dispatch_evidence


class AdmissionFenceTests(unittest.TestCase):
    def setUp(self):
        model = patch.dict('os.environ', {'ZHIJUAN_GPT_MODEL_ID': 'gpt-5.6-sol'})
        model.start(); self.addCleanup(model.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ledger = new_ledger()
        provision_ledger(self.ledger)
        self.forward = Mock(side_effect=AssertionError('provider must not run'))
        self.proxy = BudgetProxy(self.ledger, 'internal', 'fixture', forward=self.forward)
        self.body = dict(model='gpt-5.6-sol', instructions='Role: template_semantic_rebind.\nRun-Ref: task-1',
                         input='fixture')
        self.raw = json.dumps(self.body).encode()

    def evidence(self):
        return build_dispatch_evidence(self.ledger, 'task-1', None)

    def reject(self):
        with patch('tools.live_budget_proxy.prepare_request', side_effect=RuntimeError('schema')):
            return self.proxy.process('/v1/responses', 'Bearer internal', self.raw)

    def claim(self):
        transition(self.ledger, 'task-1', role='template_semantic_rebind', model='gpt-5.6-sol',
                   raw=self.raw, state='CLAIMED')

    def test_explicit_schema_rejection_is_authoritative(self):
        self.assertEqual(self.reject()[0], 503)
        evidence = self.evidence()
        self.assertEqual(evidence['verdict'], 'NEVER_DISPATCHED')
        self.assertEqual(evidence['proof_version'], 'admission-fence-v1')
        row = evidence['negative_admissions'][0]
        self.assertEqual((row['role'], row['model'], row['reason'], row['http_status']),
                         ('template_semantic_rebind', 'gpt-5.6-sol', 'strict_schema_unavailable', 503))
        self.assertEqual(len(row['request_sha256']), 64)
        self.forward.assert_not_called()

    def test_historical_absence_never_proves_zero_calls(self):
        self.assertEqual(self.evidence()['verdict'], 'NO_ADMISSION_PROOF')
        with closing(self.ledger.connect()) as db:
            db.execute('UPDATE budget SET calls=0')
        self.assertEqual(self.evidence()['verdict'], 'NO_ADMISSION_PROOF')

    def test_positive_or_unbound_any_status_blocks(self):
        self.reject()
        for ref in ('task-1', None):
            for status in ('UNKNOWN', 'SUCCEEDED', 'NOT_DISPATCHED', 'RESERVED'):
                with self.subTest(ref=ref, status=status), closing(self.ledger.connect()) as db:
                    db.execute('DELETE FROM reservations')
                    db.execute("INSERT INTO reservations (id,task_ref,status,name,created_at,updated_at,reserved_cny) VALUES (1,%s,%s,'zhijuan-workflow-20260922','test','test',1)", (ref, status))
                self.assertNotEqual(self.evidence()['verdict'], 'NEVER_DISPATCHED')

    def test_dispatch_intent_and_crash_claim_are_not_negative(self):
        self.claim()
        self.assertEqual(self.evidence()['verdict'], 'ADMISSION_CLAIMED')
        self.proxy.mark_dispatch(self.body)
        self.assertEqual(self.evidence()['verdict'], 'ADMISSION_DISPATCH_INTENT')
        with self.assertRaises(ValueError):
            transition(self.ledger, 'task-1', state='REJECTED', reason='late', http_status=503)

    def test_duplicate_rejection_cannot_reuse_fence(self):
        self.reject()
        self.assertEqual(self.reject()[0], 409)
        self.assertEqual(self.evidence()['verdict'], 'ADMISSION_CONFLICT')

    def test_concurrent_claims_cannot_both_dispatch(self):
        def claim(_):
            try:
                self.claim()
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(claim, range(2))), [False, True])
        with self.assertRaises(ValueError):
            self.proxy.mark_dispatch(self.body)
        self.assertEqual(self.evidence()['verdict'], 'ADMISSION_CONFLICT')

    def test_unauthorized_request_cannot_forge_rejection(self):
        self.assertEqual(self.proxy.process('/v1/responses', 'wrong', self.raw)[0], 401)
        self.assertEqual(self.evidence()['verdict'], 'NO_ADMISSION_PROOF')

    def test_persistence_failure_prevents_prepare_and_provider(self):
        with patch('tools.live_budget_proxy.transition', side_effect=OSError('disk')), \
                patch('tools.live_budget_proxy.prepare_request') as prepare:
            self.assertEqual(self.proxy.process('/v1/responses', 'Bearer internal', self.raw)[0], 409)
        prepare.assert_not_called()
        self.forward.assert_not_called()

    def test_sync_transport_observes_durable_dispatch_intent(self):
        prepared = dict(self.body, stream=False)
        def forward(*_):
            self.assertEqual(self.evidence()['verdict'], 'ADMISSION_DISPATCH_INTENT')
            return 200, b'{"status":"completed"}'
        self.proxy.forward = forward
        with patch('tools.live_budget_proxy.prepare_request', return_value=prepared), \
                patch('tools.live_budget_proxy.reserve', return_value=1), \
                patch('tools.live_budget_proxy.bind_receipt'), \
                patch('tools.live_budget_proxy.record_result'):
            self.assertEqual(self.proxy.process('/responses', 'Bearer internal', self.raw)[0], 200)

    def test_stream_transport_observes_durable_dispatch_intent(self):
        from tools.live_budget_stream import serve_stream
        handler = Mock(path='/responses', headers={'Authorization': 'Bearer internal'})
        def transport(*_, **__):
            self.assertEqual(self.evidence()['verdict'], 'ADMISSION_DISPATCH_INTENT')
            raise OSError('fixture disconnect')
        with patch('tools.live_budget_proxy.prepare_request', return_value=dict(self.body, stream=True)), \
                patch('tools.live_budget_stream.reserve', return_value=1), \
                patch('tools.live_budget_stream.bind_receipt'), \
                patch('tools.live_budget_stream.record_result'), \
                patch('tools.live_budget_stream.urllib.request.urlopen', side_effect=transport) as upstream:
            serve_stream(handler, self.proxy, self.raw)
        upstream.assert_called_once()
        self.assertEqual(self.evidence()['verdict'], 'ADMISSION_DISPATCH_INTENT')

    def test_proxy_proof_is_consumed_by_adapter_with_real_run_window(self):
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from reference_code.adapter_contract import RunResult
        from services.hermes_adapter.budget_receipt import attach_budget_receipt, NEVER_DISPATCHED_CODE
        since = datetime.now(timezone.utc).isoformat()
        self.reject()
        request = SimpleNamespace(task_ref='task-1', role='template_semantic_rebind', model_id='gpt-5.6-sol')
        settings = SimpleNamespace(budget_proxy_token='internal', budget_internal_url='http://fixture/internal/budget')
        def get(url, **kwargs):
            if url.endswith('/internal/receipts'):
                return SimpleNamespace(status_code=404, json=lambda: {})
            params = kwargs['params']
            status, payload = self.proxy.dispatch_evidence('Bearer internal', params['task_ref'], params['since'])
            return SimpleNamespace(status_code=status, json=lambda: json.loads(payload))
        result = RunResult('FAILED', None, (), {}, 'fixture_native_failed')
        folded = attach_budget_receipt(request, result, settings=settings, http_get=get, since=since)
        self.assertEqual((folded.status, folded.error_code), ('FAILED', NEVER_DISPATCHED_CODE))
        historical = attach_budget_receipt(request, result, settings=settings, http_get=get,
                                            since='2000-01-01T00:00:00+00:00')
        self.assertEqual(historical.status, 'UNKNOWN')
