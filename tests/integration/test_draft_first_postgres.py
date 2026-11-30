"""Draft-first PostgreSQL boundaries on an isolated, throwaway database."""
import os
import unittest
from copy import deepcopy
from uuid import uuid4

from tests.draft_fixture import paper_document, scoring_plan


@unittest.skipUnless(os.getenv('ZHIJUAN_DRAFT_FIRST_TEST_DSN'), 'isolated draft-first test DB required')
class DraftFirstPostgresTests(unittest.TestCase):
    def setUp(self):
        dsn = os.environ['ZHIJUAN_DRAFT_FIRST_TEST_DSN']
        if os.environ.get('DATABASE_URL') != dsn:
            raise unittest.SkipTest('DATABASE_URL must equal the isolated draft-first DSN')
        from services.workbench.repository import WorkbenchRepository
        from services.draft_first.repository import DraftRepository
        self.workbench = WorkbenchRepository()
        self.drafts = DraftRepository()
        self.jobs = self.drafts.jobs
        self.sid = self.workbench.create('draft-it-' + uuid4().hex)
        self.drafts.enable(self.sid, self.version(), 'enable')
        self.frozen = {'spec': {'schema_version': 1, 'mode': 'draft_first_v1', 'exam_id': self.sid,
            'title': '集成初稿', 'region': '北京', 'duration_minutes': 60, 'purpose': 'formal',
            'revision': 1, 'requirements_revision': 1, 'scope_confirmed': True,
            'content_outline': {}, 'scoring_intent': {'target_total_score_x100': None, 'deferred_issues': []},
            'layout_preferences': {'source': 'standard_draft_v1', 'paper_size': 'A4', 'columns': 1},
            'created_at': '2026-10-30T00:00:00+00:00'}, 'sources': [], 'source_state': {},
            'catalogue': {}, 'structure': {}, 'vision': [], 'epoch': 'epoch',
            'material': {'id': 'm', 'title': '教材'}}
        self.frozen['input_hash'] = self.drafts.hash(self.frozen)
        self.generation_job_id = self.drafts.admit_generation(self.sid, self.version(), 'gen', self.frozen)
        job = self.jobs.get_by_job_id(self.generation_job_id)
        self.jobs.replace({**job, 'status': 'RUNNING', 'started_at': job['updated_at']}, job['version'])

    def version(self):
        return self.workbench.get(self.sid)['version']

    def _run_job(self, job_id):
        job = self.jobs.get_by_job_id(job_id)
        return self.jobs.replace({**job, 'status': 'RUNNING'}, job['version'])

    def test_generation_apply_restore_and_immutable_history(self):
        doc = paper_document()
        rev = self.drafts.complete_generation(self.jobs.get_by_job_id(self.generation_job_id), doc,
                                              {'target_total_score_x100': None, 'deferred_issues': []})
        self.assertEqual(rev, 1)
        paper = self.drafts.paper(self.sid)
        self.assertEqual(paper['content']['revision'], 1)
        # Append-only guard.
        with self.assertRaises(Exception):
            with self.drafts.psycopg.connect(self.drafts.dsn) as conn:
                conn.execute("UPDATE draft_first_content_revisions SET content_hash='x' WHERE session_id=%s", (self.sid,))
        # Apply one edit -> revision 2.
        op_id = str(uuid4())
        request = {'operation_id': op_id, 'intent': 'MODIFY', 'base_content_revision': 1,
                   'base_scoring_revision': 0, 'target_node_ids': ['q1'],
                   'instruction': '改题干', 'referenced_file_ids': []}
        self.drafts.admit_operation(self.sid, self.version(), op_id, request)
        job = self._run_job(op_id)
        proposal = {'intent': 'MODIFY', 'base_content_revision': 1, 'target_node_ids': ['q1'],
                    'operations': [{'op': 'replace_text', 'node_id': 'q1', 'text': '新的题干'}]}
        self.drafts.complete_operation(job, proposal)
        result = self.drafts.apply_edit(self.sid, self.version(), op_id, 'apply')
        self.assertEqual(result['content_revision'], 2)
        self.assertEqual(len(self.drafts.paper(self.sid)['content_history']), 2)
        # Stale proposal: applying an older base conflicts.
        stale_op = str(uuid4())
        stale_req = {'operation_id': stale_op, 'intent': 'MODIFY', 'base_content_revision': 1,
                     'base_scoring_revision': 0, 'target_node_ids': ['q1'],
                     'instruction': '过期修改', 'referenced_file_ids': []}
        with self.assertRaises(Exception):
            self.drafts.admit_operation(self.sid, self.version(), stale_op, stale_req)
        # Restore creates a new revision, never rewriting history.
        restored = self.drafts.restore(self.sid, self.version(), 1, 'restore')
        self.assertEqual(restored['content_revision'], 3)
        self.assertEqual(len(self.drafts.paper(self.sid)['content_history']), 3)

    def test_scoring_confirm_and_artifact_stale(self):
        doc = paper_document()
        self.drafts.complete_generation(self.jobs.get_by_job_id(self.generation_job_id), doc,
                                        {'target_total_score_x100': None, 'deferred_issues': []})
        current = self.drafts.paper(self.sid)['content']
        plan = scoring_plan()
        plan['content_revision'] = current['revision']
        op_id = str(uuid4())
        self.drafts.admit_operation(self.sid, self.version(), op_id,
            {'operation_id': op_id, 'intent': 'SCORING', 'base_content_revision': current['revision'],
             'base_scoring_revision': 0, 'target_node_ids': [], 'instruction': '帮我加分值',
             'referenced_file_ids': []})
        job = self._run_job(op_id)
        self.drafts.complete_operation(job, plan)
        self.drafts.apply_scoring(self.sid, self.version(), op_id, 'apply-scoring')
        paper = self.drafts.paper(self.sid)
        self.assertEqual(paper['scoring']['revision'], 1)
        # Confirm binds content+scoring and marks the plan CUSTOMER_CONFIRMED.
        confirmation = self.drafts.confirm(self.sid, self.version(), 'confirm',
            {'content_revision': current['revision'], 'base_scoring_revision': 1,
             'scoring_not_applicable': False, 'dispositions': []})
        self.assertGreater(confirmation['scoring_revision'], 0)
        # Artifact builds READY, then a new edit invalidates it.
        self.drafts.admit_artifacts(self.sid, self.version(), 'artifacts',
            {'confirmation_id': confirmation['confirmation_id'], 'kinds': ['student_docx']})
        from services.draft_first.docx_helpers import as_bytes
        from docx import Document
        from io import BytesIO
        artifact_job = self._artifact_job()
        artifact_job = self._run_job(artifact_job['job_id'])
        self.drafts.start_artifacts(artifact_job)
        output = BytesIO()
        Document().save(output)
        self.drafts.save_artifact(artifact_job, 'student_docx',
            media='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            data=output.getvalue())
        self.assertEqual(self.drafts.paper(self.sid)['artifacts'][0]['status'], 'READY')
        edit_op = str(uuid4())
        self.drafts.admit_operation(self.sid, self.version(), edit_op,
            {'operation_id': edit_op, 'intent': 'MODIFY', 'base_content_revision': current['revision'],
             'base_scoring_revision': confirmation['scoring_revision'],
             'target_node_ids': ['q1'], 'instruction': '再改', 'referenced_file_ids': []})
        job = self._run_job(edit_op)
        self.drafts.complete_operation(job, {'intent': 'MODIFY', 'base_content_revision': current['revision'],
            'target_node_ids': ['q1'], 'operations': [{'op': 'replace_text', 'node_id': 'q1', 'text': '再次修改'}]})
        self.drafts.apply_edit(self.sid, self.version(), edit_op, 'apply-edit')
        self.assertTrue(all(item['status'] == 'STALE' for item in self.drafts.paper(self.sid)['artifacts']))

    def _artifact_job(self):
        job_id = None
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            job_id = conn.execute("SELECT job_id FROM draft_first_artifacts WHERE session_id=%s ORDER BY created_at DESC LIMIT 1",
                                  (self.sid,)).fetchone()[0]
        return self.jobs.get_by_job_id(job_id)

    def test_http_paper_route_is_wired(self):
        from fastapi.testclient import TestClient
        from services.api.main import app
        self.drafts.complete_generation(self.jobs.get_by_job_id(self.generation_job_id), paper_document(),
                                        {'target_total_score_x100': None, 'deferred_issues': []})
        with TestClient(app) as client:
            response = client.get(f'/v1/workbench/sessions/{self.sid}/paper')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['mode'], 'draft_first_v1')
        self.assertEqual(body['content']['revision'], 1)
        self.assertIsNotNone(body['render_manifest'])


if __name__ == '__main__':
    unittest.main()
