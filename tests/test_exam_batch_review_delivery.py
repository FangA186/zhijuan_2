"""Offline unit tests for Phase 3: parallel comparison, public avoidance, and role-separated ZIP export."""
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from fastapi.testclient import TestClient
from services.api.main import app
from services.exam_batches import BatchManifestRepository, current_teacher_owner
from services.exam_batches.comparison import BatchComparisonRepository
from services.exam_batches.run_repository import BatchRunRepository
from services.exam_batches.worker import advance_batch_run
from services.exam_batches.zip_export import BatchDeliveryRepository
from services.template_search.storage import TemplateFileStore
from services.workbench.repository import WorkbenchRepository
from tests.exam_batch_fixture import (
    make_curriculum, make_public_doc, open_temp_pg, seed_confirmed_artifact, seed_doc_and_score, seed_session,
)


class ExamBatchReviewDeliveryTest(unittest.TestCase):
    def setUp(self):
        self.conn, self.jobs = open_temp_pg()
        self.wb = WorkbenchRepository(self.jobs)
        self.cur = make_curriculum()
        self.mrepo = BatchManifestRepository(self.jobs)
        self.rrepo = BatchRunRepository(self.jobs)
        self.crepo = BatchComparisonRepository(self.jobs)
        self.drepo = BatchDeliveryRepository(self.jobs)
        self.tmp = tempfile.TemporaryDirectory()
        self.store = TemplateFileStore(Path(self.tmp.name))

    def tearDown(self):
        app.dependency_overrides.clear()
        self.conn.close()
        self.tmp.cleanup()

    def _create_ab_run(self):
        sid, _sel, common = seed_session(self.conn, self.wb, self.cur)
        rows = [
            {'row_id': None, 'title': '语文期中 A 卷', 'variant_label': 'A', 'scope_node_ids': ['u1', 'u2'], 'overrides': {}},
            {'row_id': None, 'title': '语文期中 B 卷', 'variant_label': 'B', 'scope_node_ids': ['u1', 'u2'], 'overrides': {}},
        ]
        saved = self.mrepo.save_manifest(
            sid, 'local-teacher', 1, 0, 'm-ab', 'parallel_ab', common, rows, curriculum=self.cur,
        )
        run = self.rrepo.start_batch_run(
            sid, 'local-teacher', saved['session_version'], saved['manifest']['manifest_revision'],
            'run-ab', 200_000, True,
        )
        return sid, run

    def test_order_independent_dedup_whitelist_scoring_and_staleness(self):
        _sid, run = self._create_ab_run()
        bp = {
            'target_total_score_x100': 2000,
            'shared_materials': ['阅读短文《钱塘江大潮》节选并回答问题'],
            'slots': [
                {'slot_id': 's1', 'hard_score_x100': 1000},
                {'slot_id': 's2', 'suggested_score_x100': 1000},
            ],
        }
        self.conn.execute(
            "UPDATE exam_batch_runs SET shared_blueprint=%s::jsonb, blueprint_status='READY' WHERE run_id=%s",
            (json.dumps(bp, ensure_ascii=False), run['run_id']),
        )
        ia, ib = run['items'][0], run['items'][1]
        seed_doc_and_score(
            self.conn, ia['child_session_id'], 1,
            make_public_doc(['阅读短文《钱塘江大潮》节选并回答问题', '根据课文内容写出观潮时江面变化的两个特点']),
            1, {'status': 'READY', 'items': [{'kind': 'question', 'points_x100': 1000}, {'kind': 'question', 'points_x100': 1000}]},
        )
        seed_doc_and_score(
            self.conn, ib['child_session_id'], 1,
            make_public_doc(['根据课文内容写出观潮时江面变化的两个特点', '阅读短文《钱塘江大潮》节选并回答问题']),
            1, {'status': 'READY', 'items': [{'kind': 'question', 'points_x100': 800}, {'kind': 'question', 'points_x100': 1200}]},
        )
        draft_cmp = self.crepo.run_comparison(run['run_id'], 'local-teacher', 'draft')
        self.assertEqual(draft_cmp['status'], 'REVIEW')
        self.assertEqual([f['code'] for f in draft_cmp['findings']], ['DUPLICATE_QUESTION'])
        self.assertEqual(draft_cmp['findings'][0]['question_label'], '1')
        self.assertEqual(draft_cmp['findings'][0]['peer_question_label'], '2')

        score_cmp = self.crepo.run_comparison(run['run_id'], 'local-teacher', 'scoring')
        self.assertEqual(score_cmp['status'], 'FAIL')
        self.assertIn('SLOT_HARD_SCORE_MISMATCH', [f['code'] for f in score_cmp['findings']])

        # Modifying paper B invalidates comparison only on B; A's confirmation stays valid
        seed_confirmed_artifact(self.conn, self.store, ia['child_session_id'], 'conf-a', 1, 1, 'art-a-docx', 'student_docx', 'student', b'PK-A-DOCX')
        seed_doc_and_score(self.conn, ib['child_session_id'], 2, make_public_doc(['新题一', '新题二']))
        listed = self.crepo.list_comparisons(run['run_id'], 'local-teacher')
        self.assertTrue(listed[0]['stale'])
        self.assertEqual(listed[0]['stale_item_ids'], [ib['item_id']])
        zbytes, _meta = self.drepo.build_role_zip(
            run['run_id'], 'local-teacher', 'student',
            [{'item_id': ia['item_id'], 'artifact_id': 'art-a-docx', 'confirmation_id': 'conf-a'}],
            store=self.store,
        )
        self.assertGreater(len(zbytes), 0)

    def test_public_avoidance_injected_sequentially_without_private_answers(self):
        _sid, run = self._create_ab_run()
        captured = []

        def fake_bp(_rid, _m, variants):
            return {'status': 'COMPLETED', 'usage_tokens': 500, 'blueprint': {
                'version': 'v1', 'shared_materials': ['白名单共享材料'],
                'slots': [{'slot_id': 's1', 'question_type': '简答题', 'objective': '修辞分析',
                           'variant_constraints': {v: {'topic': f't-{v}'} for v in variants}}],
            }}

        def fake_admit(conn, _rid, _iid, csid, finput, _att, _jobs):
            captured.append(finput)
            seed_doc_and_score(conn, csid, 1, make_public_doc(['白名单共享材料', '请分析钱塘江大潮的比喻修辞']))
            return {'status': 'COMPLETED', 'usage_tokens': 1000, 'job_id': f'job-{csid}'}

        status = advance_batch_run(run['run_id'], jobs=self.jobs, blueprint_runner=fake_bp, item_admitter=fake_admit)
        self.assertEqual(status, 'COMPLETED')
        self.assertNotIn('prior_public_avoidance', captured[0])
        avoid = captured[1]['prior_public_avoidance']
        self.assertTrue(avoid['public_only'])
        self.assertEqual(avoid['prior_stem_count'], 1)
        self.assertIn('钱塘江大潮', avoid['avoid_stems'][0]['excerpt'])

    def test_role_separated_zip_bit_exact_and_http_guards(self):
        _sid, run = self._create_ab_run()
        ia = run['items'][0]
        csid = ia['child_session_id']
        seed_doc_and_score(self.conn, csid, 1, make_public_doc(['题1']))
        files = [
            ('a1', 'student_docx', 'student', b'STUDENT-DOCX-BYTES'),
            ('a2', 'student_pdf', 'student', b'STUDENT-PDF-BYTES'),
            ('a3', 'answer_sheet_docx', 'student', b'SHEET-DOCX-BYTES'),
            ('a4', 'answer_sheet_pdf', 'student', b'SHEET-PDF-BYTES'),
            ('t1', 'teacher_answers_docx', 'teacher', b'TEACHER-ANS-DOCX'),
        ]
        for aid, kind, aud, raw in files:
            seed_confirmed_artifact(self.conn, self.store, csid, 'conf-1', 1, 1, aid, kind, aud, raw)

        zbytes, meta = self.drepo.build_role_zip(
            run['run_id'], 'local-teacher', 'student',
            [{'item_id': ia['item_id'], 'artifact_id': f[0], 'confirmation_id': 'conf-1'} for f in files[:4]],
            store=self.store,
        )
        with ZipFile(BytesIO(zbytes)) as zf:
            names = zf.namelist()
            self.assertEqual(len(names), 4)
            self.assertEqual(zf.read(names[0]), b'STUDENT-DOCX-BYTES')
            self.assertEqual(zf.read(names[3]), b'SHEET-PDF-BYTES')
        self.assertEqual(len(meta['entries']), 4)

        with self.assertRaises(PermissionError):
            self.drepo.build_role_zip(
                run['run_id'], 'local-teacher', 'student',
                [{'item_id': ia['item_id'], 'artifact_id': 't1', 'confirmation_id': 'conf-1'}],
                store=self.store,
            )
        with self.assertRaises(PermissionError):
            self.drepo.build_role_zip(
                run['run_id'], 'local-teacher', 'teacher',
                [{'item_id': ia['item_id'], 'artifact_id': 'a1', 'confirmation_id': 'conf-1'}],
                store=self.store,
            )

        client = TestClient(app)
        app.dependency_overrides[current_teacher_owner] = lambda: 'other-teacher'
        with patch('services.api.routes.workbench_batch_review_routes.BatchDeliveryRepository', return_value=self.drepo), \
             patch('services.api.routes.workbench_batch_review_routes.BatchComparisonRepository', return_value=self.crepo):
            self.assertEqual(client.get(f"/v1/workbench/batch-runs/{run['run_id']}/delivery").status_code, 403)
            self.assertEqual(client.get(f"/v1/workbench/batch-runs/{run['run_id']}/comparisons").status_code, 403)

        app.dependency_overrides[current_teacher_owner] = lambda: 'local-teacher'
        self.conn.execute("UPDATE draft_first_confirmations SET status='SUPERSEDED' WHERE confirmation_id='conf-1'")
        with patch('services.api.routes.workbench_batch_review_routes.BatchDeliveryRepository', return_value=self.drepo):
            r = client.post(
                f"/v1/workbench/batch-runs/{run['run_id']}/exports/student-zip",
                json={'items': [{'item_id': ia['item_id'], 'artifact_id': 'a1', 'confirmation_id': 'conf-1'}]},
            )
            self.assertEqual(r.status_code, 409)


if __name__ == '__main__':
    unittest.main()
