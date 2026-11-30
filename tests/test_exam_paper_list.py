"""Offline tests for Step-1 paper list groups, quotas, drafts, and group-isolated mixed_groups."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from services.api.main import app
from services.curriculum.selection import resolve_selection
from services.exam_batches import BatchManifestRepository, current_teacher_owner
from services.exam_batches.comparison import BatchComparisonRepository
from services.exam_batches.paper_list_repository import PaperListRepository
from services.exam_batches.run_repository import BatchRunRepository
from services.workbench.repository import WorkbenchRepository
from tests.exam_batch_fixture import make_curriculum, make_public_doc, open_temp_pg, seed_doc_and_score, seed_session


def _two_book_curriculum():
    base = make_curriculum()
    mats = {
        'yw-8a': SimpleNamespace(
            id='yw-8a', title='八年级上册数学', is_visible=True, subject_name='数学',
            dims={'grade': '八年级', 'subject': '数学', 'term': '上册'},
        ),
        'yw-7a': SimpleNamespace(
            id='yw-7a', title='七年级上册数学', is_visible=True, subject_name='数学',
            dims={'grade': '七年级', 'subject': '数学', 'term': '上册'},
        ),
        'yw-4a': base.repo.get_material_by_id('yw-4a'),
    }
    trees = {
        'yw-8a': [{'id': 'c3', 'title': '第3章 勾股定理'}, {'id': 'c4', 'title': '第4章 平面直角坐标系'}],
        'yw-7a': [{'id': 'c1', 'title': '第1章 有理数'}],
    }

    def get_tree(mid):
        return trees.get(mid) or base.repo.get_chapter_tree(mid)

    return SimpleNamespace(repo=SimpleNamespace(get_material_by_id=mats.get, get_chapter_tree=get_tree))


class ExamPaperListTests(unittest.TestCase):
    def setUp(self):
        self.conn, self.jobs = open_temp_pg()
        self.wb = WorkbenchRepository(self.jobs)
        self.cur = _two_book_curriculum()
        self.prepo = PaperListRepository(self.jobs)
        self.mrepo = BatchManifestRepository(self.jobs)
        self.rrepo = BatchRunRepository(self.jobs)
        self.crepo = BatchComparisonRepository(self.jobs)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.conn.close()

    def test_crud_idempotency_quota_and_bulk_grades(self):
        sid, sel8, _common = seed_session(self.conn, self.wb, self.cur)
        sel_m8 = resolve_selection([{'material_id': 'yw-8a', 'node_ids': ['c3', 'c4']}], repository=self.cur.repo)
        sel_m7 = resolve_selection([{'material_id': 'yw-7a', 'node_ids': ['c1']}], repository=self.cur.repo)

        # Add 3 parallel papers -> idempotent duplicate key does not double-count
        res1 = self.prepo.add_group(sid, 'local-teacher', {
            'mode': 'parallel', 'paper_count': 3, 'curriculum_selection': sel_m8, 'prompt_text': '难度相近',
        }, 'k1')
        res2 = self.prepo.add_group(sid, 'local-teacher', {
            'mode': 'parallel', 'paper_count': 3, 'curriculum_selection': sel_m8, 'prompt_text': '难度相近',
        }, 'k1')
        self.assertEqual(res1['group']['group_id'], res2['group']['group_id'])
        self.assertEqual(res2['paper_list']['total_papers'], 3)

        # Update 3 -> 6 parallel papers (no hardcoded 4-5 limit)
        gid = res1['group']['group_id']
        upd = self.prepo.update_group(sid, 'local-teacher', gid, {
            'mode': 'parallel', 'paper_count': 6, 'curriculum_selection': sel_m8, 'prompt_text': '难度相近',
        }, 'k2')
        self.assertEqual(upd['paper_list']['total_papers'], 6)
        self.assertEqual(upd['paper_list']['remaining_papers'], 6)

        # Exceeding remaining quota (6 left) returns exact remaining message
        with self.assertRaises(ValueError) as ctx:
            self.prepo.add_group(sid, 'local-teacher', {
                'mode': 'parallel', 'paper_count': 7, 'curriculum_selection': sel_m8,
            }, 'k3')
        self.assertIn('还可加入 6 张', str(ctx.exception))

        # Bulk add 6 single groups via material_id + whole_book on fresh session -> 6 total, update one 1 -> 3 -> 8 total
        sid2 = self.wb.create('second-session-grades', draft_first=True)
        bulk = self.prepo.bulk_add_groups(sid2, 'local-teacher', [
            {'mode': 'single', 'title': f'{g}年级上册数学', 'material_id': 'yw-7a', 'whole_book': True}
            for g in ('一', '二', '三', '四', '五', '六')
        ], 'kb1', curriculum=self.cur)
        self.assertEqual(bulk['paper_list']['total_papers'], 6)
        self.assertEqual(bulk['added_groups'][0]['curriculum_selection']['textbooks'][0]['material_id'], 'yw-7a')
        g0 = bulk['added_groups'][0]['group_id']
        upd2 = self.prepo.update_group(sid2, 'local-teacher', g0, {
            'mode': 'parallel', 'paper_count': 3, 'title': '一年级上册数学', 'curriculum_selection': sel_m7, 'reset_form': True,
        }, 'kb2')
        self.assertEqual(len(upd2['paper_list']['groups']), 6)
        self.assertEqual(upd2['paper_list']['total_papers'], 8)
        self.assertIsNone(self.wb.get(sid2)['state'].get('curriculum_selection'))

        # Delete & position resequence
        removed = self.prepo.delete_group(sid2, 'local-teacher', g0)
        self.assertEqual(len(removed['paper_list']['groups']), 5)
        self.assertEqual([g['position'] for g in removed['paper_list']['groups']], [0, 1, 2, 3, 4])

    def test_draft_isolation_http_guards_and_mixed_groups_comparison(self):
        sid, _sel, common = seed_session(self.conn, self.wb, self.cur)
        # Simulate auto-reset Step-1 form (parent session has NO active curriculum_selection or material_id)
        row = self.conn.execute('SELECT snapshot FROM workbench_sessions WHERE session_id=%s', (sid,)).fetchone()
        st = dict(row[0])
        st.pop('curriculum_selection', None)
        st.pop('material_understanding', None)
        self.conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                          (__import__('json').dumps(st), sid))

        sel_m8 = resolve_selection([{'material_id': 'yw-8a', 'node_ids': ['c3', 'c4']}], repository=self.cur.repo)
        sel_m7 = resolve_selection([{'material_id': 'yw-7a', 'node_ids': ['c1']}], repository=self.cur.repo)
        g8 = self.prepo.add_group(sid, 'local-teacher', {
            'mode': 'parallel', 'paper_count': 2, 'curriculum_selection': sel_m8, 'prompt_text': '难度相近',
        }, 'm8')['group']
        g7 = self.prepo.add_group(sid, 'local-teacher', {
            'mode': 'single', 'curriculum_selection': sel_m7, 'prompt_text': '基础运算',
        }, 'm7')['group']

        # Draft form stored without changing badge count (total stays 3)
        draft_res = self.prepo.save_draft(sid, 'local-teacher', {'mode': 'single', 'prompt_text': '半填草稿'})
        self.assertEqual(draft_res['paper_list']['total_papers'], 3)
        self.assertEqual(draft_res['draft_form']['prompt_text'], '半填草稿')

        # Cross-owner HTTP check -> 403 without AI explainer
        client = TestClient(app)
        app.dependency_overrides[current_teacher_owner] = lambda: 'other-teacher'
        with patch('services.api.routes.workbench_paper_list_routes.PaperListRepository', return_value=self.prepo):
            self.assertEqual(client.get(f'/v1/workbench/sessions/{sid}/paper-list').status_code, 403)

        # Save mixed_groups manifest even though parent curriculum_selection is None
        common_clean = {k: v for k, v in common.items() if k not in ('material_id', 'curriculum_selection_hash')}
        rows = [
            {'row_id': None, 'group_id': g8['group_id'], 'group_mode': 'parallel', 'title': '八年级上册数学 第 1 卷',
             'variant_label': 'A', 'scope_node_ids': ['c3', 'c4'], 'curriculum_selection': sel_m8, 'overrides': {'row_requirements': '难度相近'}},
            {'row_id': None, 'group_id': g8['group_id'], 'group_mode': 'parallel', 'title': '八年级上册数学 第 2 卷',
             'variant_label': 'B', 'scope_node_ids': ['c3', 'c4'], 'curriculum_selection': sel_m8, 'overrides': {'row_requirements': '难度相近'}},
            {'row_id': None, 'group_id': g7['group_id'], 'group_mode': 'single', 'title': '七年级上册数学',
             'variant_label': None, 'scope_node_ids': ['c1'], 'curriculum_selection': sel_m7,
             'overrides': {'duration_minutes': 60, 'row_requirements': '基础运算'}},
        ]
        ver = self.wb.get(sid)['version']
        saved = self.mrepo.save_manifest(sid, 'local-teacher', ver, 0, 'mix-1', 'mixed_groups', common_clean, rows, curriculum=self.cur)
        self.assertEqual(saved['manifest']['mode'], 'mixed_groups')
        self.assertTrue(saved['manifest']['ready_for_generation'])

        run = self.rrepo.start_batch_run(sid, 'local-teacher', saved['session_version'], saved['manifest']['manifest_revision'], 'run-mix', 200_000, True)
        # Child 3 (7th grade) carries 7th-grade selection; comparison ignores 7th-grade single paper
        c3_row = self.conn.execute('SELECT snapshot FROM workbench_sessions WHERE session_id=%s', (run['items'][2]['child_session_id'],)).fetchone()[0]
        self.assertEqual(c3_row['curriculum_selection']['textbooks'][0]['material_id'], 'yw-7a')
        seed_doc_and_score(self.conn, run['items'][0]['child_session_id'], 1, make_public_doc(['已知勾股定理直角边为3和4求斜边长度是多少']))
        seed_doc_and_score(self.conn, run['items'][1]['child_session_id'], 1, make_public_doc(['另一道完全不同的平面直角坐标系象限判断题目']))
        seed_doc_and_score(self.conn, run['items'][2]['child_session_id'], 1, make_public_doc(['已知勾股定理直角边为3和4求斜边长度是多少']))
        cmp = self.crepo.run_comparison(run['run_id'], 'local-teacher', 'draft')
        self.assertEqual(cmp['status'], 'PASS')
        self.assertEqual(cmp['summary']['compared_count'], 2)


if __name__ == '__main__':
    unittest.main()
