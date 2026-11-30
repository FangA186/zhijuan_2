"""Real transactions for review resumption without a dispatcher or model."""
from copy import deepcopy
from unittest.mock import patch
from tests.integration.test_draft_layout_postgres import DraftLayoutPostgresTests
from services.draft_first.layout_review_state import build_visual_review
from services.template_search.storage import TemplateFileStore
from services.workbench.repository import WorkbenchConflict


class ReviewTransactions(DraftLayoutPostgresTests):
    def paused_layout(self):
        identifier = self.completed_layout()
        job = self.jobs.get_by_job_id(identifier)
        raw = TemplateFileStore().read(job['input']['source']['storage_key'])
        asset = TemplateFileStore().save('review-test-' + self.sid, 'candidate.docx', raw)
        review = build_visual_review(status='PAUSED', applied_repair_rounds=2,
            issues=[{'page': 1, 'message': '需要调整选项布局'}], candidate_sha256=asset['sha256'],
            content_revision=1, usage={'total_tokens': 20, 'runs': 3}, can_continue=True)
        job.update(status='PAUSED', repair_rounds=2, repair_limit=2,
                   review_audit=[{'candidate_sha256': asset['sha256'], 'calls': []}])
        job['result'].update(visual_review=review, candidate_sha256=asset['sha256'], previews=[asset])
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            self.drafts._set_job(conn, job)
        return job, asset

    def test_continue_double_click_history_and_stale_candidate(self):
        job, asset = self.paused_layout()
        version = self.version()
        with self.assertRaises(ValueError):
            self.drafts.continue_layout_review(self.sid, version, 'denied', job['job_id'], 1, asset['sha256'])
        with self.assertRaises(WorkbenchConflict):
            self.drafts.continue_layout_review(self.sid, version, 'stale', job['job_id'], 1, 'f'*64, True)
        args = (self.sid, version, 'confirmed', job['job_id'], 1, asset['sha256'], True)
        next_id = self.drafts.continue_layout_review(*args)
        self.assertEqual(self.drafts.continue_layout_review(*args), next_id)
        continued = self.jobs.get_by_job_id(next_id)
        self.assertEqual(continued['repair_rounds'], 2)
        self.assertEqual(continued['repair_limit'], 5)
        self.assertEqual(continued['review_audit'], job['review_audit'])
        self.assertEqual(continued['review_usage']['total_tokens'], 20)
        self.assertEqual(self.jobs.get_by_job_id(job['job_id'])['status'], 'CONTINUED')
        self.assertEqual(self.drafts.paper(self.sid)['layout']['job']['visual_review']['status'], 'PENDING')
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            count = conn.execute('SELECT count(*) FROM generation_job_outbox WHERE job_id=%s', (next_id,)).fetchone()[0]
        self.assertEqual(count, 1)

    def test_new_key_cannot_reset_existing_review_budget(self):
        job, _ = self.paused_layout()
        source = TemplateFileStore().read(job['input']['source']['storage_key'])
        with patch('services.draft_first.input._reference_docx', return_value=(source, {})), \
             patch('services.draft_first.layout_source.layout_structure', return_value={}), \
             patch('services.draft_first.layout_source.validate_layout_source'):
            with self.assertRaisesRegex(WorkbenchConflict, '不能新建'):
                self.drafts.admit_layout(self.sid, self.version(), 'other-format', authorize_model=True)

    def test_cancelled_worker_cannot_apply_late_result(self):
        job, _ = self.paused_layout()
        job['status'] = 'RUNNING'
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn:
            self.drafts._set_job(conn, job)
            cancelled = deepcopy(job); cancelled['status'] = 'CANCELLED'
            self.drafts._set_job(conn, cancelled)
        with self.assertRaises(WorkbenchConflict):
            self.drafts.finish_layout(job, 'COMPLETED', None, job['result'])
        self.assertEqual(self.jobs.get_by_job_id(job['job_id'])['status'], 'CANCELLED')
