"""Offline fault-injection and contract tests for phase-2 exam batch runs."""
from hashlib import sha256
import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from services.api.main import app
from services.exam_batches import BatchManifestRepository, current_teacher_owner
from services.exam_batches.budget import (
    BudgetExceededError, estimate_call_upper_bound, mark_call_reconciling,
    reserve_call_tokens, settle_call_tokens,
)
from services.exam_batches.frozen_snapshot import read_frozen_reference_docx
from services.exam_batches.history import list_grouped_history
from services.exam_batches.run_repository import BatchRunRepository
from services.exam_batches.worker import advance_batch_run
from services.workbench.repository import WorkbenchConflict, WorkbenchRepository
from tests.exam_batch_fixture import make_curriculum, open_temp_pg, seed_session


class _MemStore:
    def __init__(self, blobs):
        self.blobs = blobs

    def read(self, key):
        return self.blobs[key]


class ExamBatchRunsTests(unittest.TestCase):
    def setUp(self):
        self.conn, self.jobs = open_temp_pg()
        self.addCleanup(self.conn.close)
        self.curriculum = make_curriculum()
        self.wb = WorkbenchRepository(self.jobs)
        self.manifest_repo = BatchManifestRepository(self.jobs)
        self.run_repo = BatchRunRepository(self.jobs)

    def _unit_manifest(self):
        sid, _, common = seed_session(self.conn, self.wb, self.curriculum)
        rows = [
            {'row_id': None, 'title': '第一单元练习卷', 'scope_node_ids': ['u1'], 'overrides': {}},
            {'row_id': None, 'title': '第二单元练习卷', 'scope_node_ids': ['u2'], 'overrides': {}},
            {'row_id': None, 'title': '第三单元练习卷', 'scope_node_ids': ['u3'],
             'overrides': {'row_requirements': '侧重阅读'}},
            {'row_id': None, 'title': '第四单元练习卷', 'scope_node_ids': ['u4'], 'overrides': {}},
        ]
        saved = self.manifest_repo.save_manifest(
            sid, 'local-teacher', 1, 0, 'm1', 'unit_series', common, rows, curriculum=self.curriculum,
        )
        return sid, saved

    def test_dual_tab_dedup_explicit_reopen_and_sibling_isolation(self):
        sid, saved = self._unit_manifest()
        ver, rev = saved['session_version'], saved['manifest']['manifest_revision']
        r1 = self.run_repo.start_batch_run(sid, 'local-teacher', ver, rev, 'tab-a-key', 100_000, True)
        r2 = self.run_repo.start_batch_run(sid, 'local-teacher', ver, rev, 'tab-b-key', 100_000, True)
        self.assertEqual(r1['run_id'], r2['run_id'])
        self.assertEqual(len(r1['items']), 4)

        cur_ver = self.wb.get(sid)['version']
        r3 = self.run_repo.start_batch_run(sid, 'local-teacher', cur_ver, rev, 'reopen-key', 100_000, True, reopen=True)
        self.assertNotEqual(r1['run_id'], r3['run_id'])
        grouped = list_grouped_history('local-teacher', jobs=self.jobs)
        self.assertEqual(len(grouped['batches']), 2)
        self.assertEqual(len(grouped['standalone']), 0)

        frozen_inputs = [r[0] for r in self.conn.execute(
            'SELECT frozen_input FROM exam_batch_run_items WHERE run_id=%s ORDER BY position', (r1['run_id'],),
        ).fetchall()]
        self.assertIn('侧重阅读', frozen_inputs[2]['effective_requirements'])
        for idx in (0, 1, 3):
            self.assertNotIn('侧重阅读', frozen_inputs[idx]['effective_requirements'])
        self.assertEqual(frozen_inputs[2]['scope_summary'], '第三单元')

    def test_frozen_template_ref_survives_template_upgrade_and_source_removal(self):
        sid, saved = self._unit_manifest()
        old_bytes, new_bytes = b'OLD-DOCX-V1', b'NEW-DOCX-V2'
        old_sha = sha256(old_bytes).hexdigest()
        bundle_v1 = {'assets': [{'role': 'original', 'asset_id': 'a1', 'storage_key': 'k/v1.docx',
                                 'sha256': old_sha, 'media_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}]}
        self.conn.execute(
            'INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) VALUES (%s,%s,%s::jsonb)',
            ('tpl-1', 'rev-1', json.dumps(bundle_v1)),
        )
        self.conn.execute(
            "UPDATE workbench_sessions SET snapshot=jsonb_set(snapshot,'{material_reference_id}','\"tpl-1\"'::jsonb) WHERE session_id=%s",
            (sid,),
        )
        run = self.run_repo.start_batch_run(sid, 'local-teacher', saved['session_version'], 1, 'k-tpl', 100_000, True)
        # Upgrade template to v2 and clear source session reference.
        self.conn.execute(
            "UPDATE exam_template_document_sources SET source_revision='rev-2', source_bundle='{\"assets\":[]}'::jsonb WHERE template_id='tpl-1'",
        )
        self.conn.execute(
            "UPDATE workbench_sessions SET snapshot=snapshot - 'material_reference_id' WHERE session_id=%s", (sid,),
        )
        child_input = self.conn.execute(
            'SELECT frozen_input FROM exam_batch_run_items WHERE run_id=%s ORDER BY position LIMIT 1', (run['run_id'],),
        ).fetchone()[0]
        data, refs = read_frozen_reference_docx(child_input['structure'], store=_MemStore({'k/v1.docx': old_bytes, 'k/v2.docx': new_bytes}))
        self.assertEqual(data, old_bytes)
        self.assertEqual(refs['source_revision'], 'rev-1')

    def test_budget_hard_cap_idempotent_settlement_and_reconciling_lock(self):
        sid, saved = self._unit_manifest()
        run = self.run_repo.start_batch_run(sid, 'local-teacher', saved['session_version'], 1, 'k-b', 100_000, True)
        rid, item0 = run['run_id'], run['items'][0]['item_id']
        bound = estimate_call_upper_bound(b'{"max_tokens":4096,"messages":[{"role":"user","content":"hi"}]}')
        self.assertGreater(bound, 4096)
        reserve_call_tokens(self.conn, run_id=rid, item_id=item0, reservation_id='r1', stage='draft_generation', upper_bound=70_000)
        s1 = settle_call_tokens(self.conn, reservation_id='r1', actual_tokens=70_000, receipt_id='rcpt-1')
        s2 = settle_call_tokens(self.conn, reservation_id='r1', actual_tokens=70_000, receipt_id='rcpt-1')
        self.assertFalse(s1['duplicate'])
        self.assertTrue(s2['duplicate'])
        reserve_call_tokens(self.conn, run_id=rid, item_id=item0, reservation_id='r2', stage='repair', upper_bound=20_000)
        with self.assertRaises(BudgetExceededError):
            reserve_call_tokens(self.conn, run_id=rid, item_id=item0, reservation_id='r3', stage='repair', upper_bound=15_000)
        mark_call_reconciling(self.conn, reservation_id='r2')
        got = self.run_repo.get_run(rid, 'local-teacher')
        self.assertEqual(got['status'], 'RECONCILING')
        self.assertEqual(got['budget']['settled_tokens'], 70_000)
        self.assertEqual(got['budget']['reserved_tokens'], 20_000)
        with self.assertRaises(WorkbenchConflict):
            self.run_repo.retry_item(rid, item0, 'local-teacher', 'rt-block', True)

    def test_ab_blueprint_reconciling_gates_children_and_retry_reuses_blueprint(self):
        sid, _, common = seed_session(self.conn, self.wb, self.curriculum)
        rows = [
            {'row_id': None, 'title': '期中（A卷）', 'variant_label': 'A', 'scope_node_ids': [], 'overrides': {}},
            {'row_id': None, 'title': '期中（B卷）', 'variant_label': 'B', 'scope_node_ids': [], 'overrides': {}},
        ]
        saved = self.manifest_repo.save_manifest(sid, 'local-teacher', 1, 0, 'ab1', 'parallel_ab', common, rows, curriculum=self.curriculum)
        run = self.run_repo.start_batch_run(sid, 'local-teacher', saved['session_version'], 1, 'ab-run', 120_000, True)
        rid = run['run_id']

        st = advance_batch_run(rid, jobs=self.jobs, blueprint_runner=lambda *_: {'status': 'UNKNOWN'})
        self.assertEqual(st, 'RECONCILING')
        self.assertEqual([i['status'] for i in self.run_repo.get_run(rid, 'local-teacher')['items']], ['PENDING', 'PENDING'])

        # Simulate blueprint recovery -> freeze -> A fails, B succeeds -> retry A reuses same blueprint.
        self.conn.execute("UPDATE exam_batch_runs SET status='BLUEPRINTING', blueprint_status='PENDING' WHERE run_id=%s", (rid,))
        self.conn.execute("DELETE FROM exam_batch_budget_reservations WHERE run_id=%s", (rid,))
        bp = {'target_total_score_x100': 10000, 'slots': [
            {'slot_id': 's1', 'question_type': 'choice', 'objective': '识字', 'suggested_score_x100': 1000,
             'variant_contexts': {'A': '校园', 'B': '家庭'}}]}
        calls = []
        def admit(conn, r_id, item_id, c_sid, finput, attempt, _jobs):
            calls.append((item_id, attempt, (finput.get('shared_blueprint') or {}).get('blueprint_hash')))
            if len(calls) == 1:
                return {'status': 'FAILED', 'error': 'simulated A failure', 'usage_tokens': 3000}
            return {'status': 'COMPLETED', 'job_id': f'j-{len(calls)}', 'usage_tokens': 4000}

        st2 = advance_batch_run(rid, jobs=self.jobs,
                                blueprint_runner=lambda *_: {'status': 'COMPLETED', 'blueprint': bp, 'usage_tokens': 2000},
                                item_admitter=admit)
        self.assertEqual(st2, 'PARTIAL_FAILED')
        after = self.run_repo.get_run(rid, 'local-teacher')
        self.assertEqual([i['status'] for i in after['items']], ['FAILED', 'COMPLETED'])
        bp_hash = after['blueprint']['blueprint_hash']
        self.assertEqual(calls[0][2], bp_hash)
        self.assertEqual(calls[1][2], bp_hash)

        self.run_repo.retry_item(rid, after['items'][0]['item_id'], 'local-teacher', 'retry-a', True)
        st3 = advance_batch_run(rid, jobs=self.jobs, item_admitter=admit)
        self.assertEqual(st3, 'COMPLETED')
        self.assertEqual(calls[2][2], bp_hash)

    def test_cancel_and_cross_teacher_403_http(self):
        sid, saved = self._unit_manifest()
        run = self.run_repo.start_batch_run(sid, 'local-teacher', saved['session_version'], 1, 'k-c', 100_000, True)
        rid = run['run_id']
        from services.api.routes import workbench_batch_run_routes as route_mod
        orig = route_mod.BatchRunRepository
        route_mod.BatchRunRepository = lambda: self.run_repo
        self.addCleanup(lambda: setattr(route_mod, 'BatchRunRepository', orig))
        client = TestClient(app)
        app.dependency_overrides[current_teacher_owner] = lambda: 'other-teacher'
        self.addCleanup(app.dependency_overrides.clear)
        with patch('services.public_errors.fastapi.explain', side_effect=AssertionError('no AI')):
            self.assertEqual(client.get(f'/v1/workbench/batch-runs/{rid}').status_code, 403)
            self.assertEqual(client.post(f'/v1/workbench/batch-runs/{rid}/cancel', headers={'Idempotency-Key': 'c1'}).status_code, 403)
        cancelled = self.run_repo.cancel_remaining(rid, 'local-teacher', 'c2')
        self.assertEqual(cancelled['status'], 'CANCELLED')
        self.assertTrue(all(i['status'] == 'CANCELLED' for i in cancelled['items']))
