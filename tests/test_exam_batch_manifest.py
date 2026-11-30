"""Offline unit and FastAPI contract tests for phase-1 exam batch manifests."""
import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from services.api.main import app
from services.exam_batches import BatchManifestRepository, current_teacher_owner
from services.exam_batches.prefill import build_prefill_suggestion
from services.material_understanding.runtime import validate as validate_mu
from services.workbench.repository import WorkbenchConflict, WorkbenchRepository
from tests.exam_batch_fixture import make_curriculum, open_temp_pg, seed_session


class ExamBatchManifestTests(unittest.TestCase):
    def setUp(self):
        self.conn, self.jobs = open_temp_pg()
        self.addCleanup(self.conn.close)
        self.curriculum = make_curriculum()
        self.wb = WorkbenchRepository(self.jobs)
        self.repo = BatchManifestRepository(self.jobs)

    def _rows_four(self):
        return [
            {'row_id': None, 'title': '第一单元练习卷', 'scope_node_ids': ['u1'], 'overrides': {}},
            {'row_id': None, 'title': '第二单元练习卷', 'scope_node_ids': ['u2'], 'overrides': {}},
            {'row_id': None, 'title': '第三单元练习卷', 'scope_node_ids': ['u3'],
             'overrides': {'row_requirements': '侧重阅读', 'target_total_score_x100': 8000}},
            {'row_id': None, 'title': '第四单元练习卷', 'scope_node_ids': ['u4'], 'overrides': {}},
        ]

    def test_parallel_ab_blocks_comparability_overrides(self):
        sid, _, common = seed_session(self.conn, self.wb, self.curriculum)
        rows = [
            {'row_id': None, 'title': '期中测试（A卷）', 'variant_label': 'A', 'scope_node_ids': [], 'overrides': {}},
            {'row_id': None, 'title': '期中测试（B卷）', 'variant_label': 'B', 'scope_node_ids': [],
             'overrides': {'difficulty_level': 'hard', 'target_total_score_x100': 12000}},
        ]
        res = self.repo.save_manifest(
            sid, 'local-teacher', 1, 0, 'k1', 'parallel_ab', common, rows, curriculum=self.curriculum,
        )
        m = res['manifest']
        self.assertFalse(m['ready_for_generation'])
        codes = [i['code'] for i in m['rows'][1]['validation_issues']]
        self.assertEqual(codes.count('FORBIDDEN_OVERRIDE'), 2)

    def test_unit_series_derived_selection_inheritance_and_restore(self):
        sid, _, common = seed_session(self.conn, self.wb, self.curriculum)
        res = self.repo.save_manifest(
            sid, 'local-teacher', 1, 0, 'k1', 'unit_series', common, self._rows_four(), curriculum=self.curriculum,
        )
        m = res['manifest']
        self.assertTrue(m['ready_for_generation'])
        hashes = [r['derived_selection_hash'] for r in m['rows']]
        self.assertEqual(len(set(hashes)), 4)
        self.assertEqual(m['rows'][2]['effective_values']['row_requirements'], '侧重阅读')
        self.assertEqual(m['rows'][2]['effective_values']['target_total_score_x100'], 8000)

        updated_rows = [{k: r[k] for k in ('row_id', 'title', 'scope_node_ids', 'overrides')} for r in m['rows']]
        common2 = {**common, 'target_total_score_x100': 12000}
        res2 = self.repo.save_manifest(
            sid, 'local-teacher', res['session_version'], m['manifest_revision'], 'k2',
            'unit_series', common2, updated_rows, curriculum=self.curriculum,
        )
        m2 = res2['manifest']
        self.assertEqual(m2['rows'][0]['effective_values']['target_total_score_x100'], 12000)
        self.assertEqual(m2['rows'][2]['effective_values']['target_total_score_x100'], 8000)

        updated_rows[2]['overrides'] = {'row_requirements': '侧重阅读'}
        res3 = self.repo.save_manifest(
            sid, 'local-teacher', res2['session_version'], m2['manifest_revision'], 'k3',
            'unit_series', common2, updated_rows, curriculum=self.curriculum,
        )
        self.assertEqual(res3['manifest']['rows'][2]['effective_values']['target_total_score_x100'], 12000)

    def test_conflicts_optimistic_lock_idempotency_and_stale(self):
        sid, _, common = seed_session(self.conn, self.wb, self.curriculum, with_structure=True)
        bad_rows = [
            {'row_id': None, 'title': '重复卷', 'scope_node_ids': ['u5'], 'overrides': {}},
            {'row_id': None, 'title': '重复卷', 'scope_node_ids': ['u3'], 'overrides': {'target_total_score_x100': 8000}},
        ]
        res = self.repo.save_manifest(
            sid, 'local-teacher', 1, 0, 'bad1', 'unit_series', common, bad_rows, curriculum=self.curriculum,
        )
        m = res['manifest']
        self.assertFalse(m['ready_for_generation'])
        all_codes = {i['code'] for r in m['rows'] for i in r['validation_issues']}
        self.assertEqual(all_codes, {'OUT_OF_PARENT_SCOPE', 'DUPLICATE_TITLE', 'TEMPLATE_CONFLICT'})

        replay = self.repo.save_manifest(
            sid, 'local-teacher', 1, 0, 'bad1', 'unit_series', common, bad_rows, curriculum=self.curriculum,
        )
        self.assertEqual(replay['manifest']['manifest_revision'], 1)
        with self.assertRaises(WorkbenchConflict):
            self.repo.save_manifest(
                sid, 'local-teacher', 1, 0, 'bad1', 'unit_series', common, self._rows_four(), curriculum=self.curriculum,
            )
        with self.assertRaises(WorkbenchConflict):
            self.repo.save_manifest(
                sid, 'local-teacher', res['session_version'], 0, 'bad2', 'unit_series', common,
                self._rows_four(), curriculum=self.curriculum,
            )

        self.conn.execute(
            'INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) '
            "VALUES ('m1',%s,1,'h','{\"id\":\"m1\",\"role\":\"user\",\"text\":\"新要求\"}'::jsonb)",
            (sid,),
        )
        got = self.repo.get_manifest(sid, 'local-teacher')
        self.assertTrue(got['manifest']['stale'])
        self.assertFalse(got['manifest']['ready_for_generation'])
        self.assertEqual(len(got['manifest']['rows']), 2)

    def test_prefill_ambiguous_and_malformed_downgrade(self):
        suggestion = {
            'confidence': 'high',
            'mode': 'unit_series',
            'rows': [
                {'title': '复习卷一', 'unit_query': '复习'},
                {'title': '第三单元卷', 'unit_query': '第三单元', 'row_requirements': '侧重阅读'},
            ],
        }
        sid, _, _ = seed_session(self.conn, self.wb, self.curriculum, suggestion=suggestion)
        got = self.repo.get_manifest(sid, 'local-teacher')
        prefill = got['prefill_suggestion']
        self.assertEqual(prefill['rows'][0]['validation_issues'][0]['code'], 'AMBIGUOUS_UNIT')
        self.assertEqual(len(prefill['rows'][0]['validation_issues'][0]['candidates']), 2)
        self.assertEqual(prefill['rows'][1]['scope_node_ids'], ['u3'])

        dirty_mu = {
            'schema_version': 1, 'status': 'READY',
            'values': {k: None for k in ('title', 'region', 'duration_minutes', 'purpose', 'difficulty_level',
                'difficulty_distribution', 'reference_question_policy', 'content_requirements',
                'target_total_score_x100', 'paper_delivery')},
            'field_issues': [], 'source_status': [{'source_id': 'one', 'status': 'read', 'message': None}],
            'multi_paper_suggestion': {'confidence': 'high', 'mode': 'bad_mode', 'rows': []},
        }
        validated = validate_mu(dirty_mu, {'sources': [{'source_id': 'one'}]})
        self.assertIsNone(validated['multi_paper_suggestion'])
        self.assertIsNone(build_prefill_suggestion({'state': {'material_understanding': {**validated, 'status': 'COMPLETED'}}}))

    def test_clear_and_reenable_and_http_routes_auth_and_409_guard(self):
        sid, _, common = seed_session(self.conn, self.wb, self.curriculum)
        saved = self.repo.save_manifest(
            sid, 'local-teacher', 1, 0, 's1', 'unit_series', common, self._rows_four(), curriculum=self.curriculum,
        )
        setup_id = self.wb.get(sid)['state']['draft_setup']['setup_id']

        import services.exam_batches as batch_pkg
        from services.api.routes import workbench_batch_routes as batch_route_mod
        from services.api.routes import workbench_setup_routes as setup_route_mod
        from services.draft_first.repository import DraftRepository
        orig_batch_route, orig_pkg_repo = batch_route_mod.BatchManifestRepository, batch_pkg.BatchManifestRepository
        orig_draft_repo = setup_route_mod.DraftRepository
        batch_route_mod.BatchManifestRepository = lambda: self.repo
        batch_pkg.BatchManifestRepository = lambda: self.repo
        setup_route_mod.DraftRepository = lambda: DraftRepository(self.jobs)
        self.addCleanup(lambda: setattr(batch_route_mod, 'BatchManifestRepository', orig_batch_route))
        self.addCleanup(lambda: setattr(batch_pkg, 'BatchManifestRepository', orig_pkg_repo))
        self.addCleanup(lambda: setattr(setup_route_mod, 'DraftRepository', orig_draft_repo))

        client = TestClient(app)
        app.dependency_overrides[current_teacher_owner] = lambda: 'other-teacher'
        self.addCleanup(app.dependency_overrides.clear)
        with patch('services.public_errors.fastapi.explain', side_effect=lambda err: err) as explainer:
            self.assertEqual(client.get(f'/v1/workbench/sessions/{sid}/batch-manifest').status_code, 403)
            self.assertEqual(client.put(
                f'/v1/workbench/sessions/{sid}/batch-manifest',
                headers={'Idempotency-Key': 'x1'},
                json={'target_version': saved['session_version'], 'expected_manifest_revision': 1,
                      'mode': 'unit_series', 'common_values': common, 'rows': self._rows_four()},
            ).status_code, 403)
            self.assertEqual(client.delete(
                f'/v1/workbench/sessions/{sid}/batch-manifest?target_version={saved["session_version"]}&expected_manifest_revision=1',
                headers={'Idempotency-Key': 'x2'},
            ).status_code, 403)
            explainer.assert_not_called()

            app.dependency_overrides[current_teacher_owner] = lambda: 'local-teacher'
            gen_resp = client.post(
                f'/v1/workbench/sessions/{sid}/preparation/generate',
                headers={'Idempotency-Key': 'g1'},
                json={'target_version': saved['session_version'], 'setup_id': setup_id, 'authorize_model': True},
            )
            self.assertEqual(gen_resp.status_code, 409)

        cleared = self.repo.clear_manifest(sid, 'local-teacher', saved['session_version'], 1, 'clr1')
        self.assertFalse(cleared['enabled'])
        self.assertFalse(self.repo.has_active_manifest(sid))
        self.assertIsNotNone(self.wb.get(sid)['state'].get('draft_setup'))

        re_enabled = self.repo.save_manifest(
            sid, 'local-teacher', cleared['session_version'], 0, 're1', 'unit_series',
            common, self._rows_four(), curriculum=self.curriculum,
        )
        self.assertEqual(re_enabled['manifest']['manifest_revision'], 3)
