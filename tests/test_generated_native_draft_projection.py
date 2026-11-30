"""A current REVIEW draft must neither look historical nor imply approval."""
import copy
import unittest
from uuid import NAMESPACE_URL, uuid5
from unittest.mock import Mock, patch
from services.workbench.generated_file_projection import current_native_draft
from services.workbench.native_template_workflow import digest
from services.workbench.generation_reconcile import _render


def fixture():
    structure = {'template_id': 'template', 'version': 3}
    frozen = {'mode': 'native', 'template_id': 'template', 'structure_version': 3,
              'structure_digest': digest(structure), 'semantic_digest': 'semantic',
              'source_sha256': 'source', 'manifest_digest': 'manifest'}
    report = {'status': 'REVIEW', 'accepted': False, 'source_sha256': 'source',
              'manifest_digest': 'manifest', 'student_pdf_sha256': 'pdfhash'}
    workflow = {'stage': 'completed', 'generation_mode': 'student_only',
                'file_job_id': 'job', 'generation_job_id': 'job', 'render_fit_report': report}
    data = {'session_id': 'session', 'exam_id': 'exam', 'state': {'structure': structure,
        'workflow': workflow, 'native_template': {'manifest': {'source_sha256': 'source',
        'manifest_digest': 'manifest'}, 'semantic_digest': 'semantic',
        'system_validation': {'status': 'DRAFT_ONLY_READY', 'publication_approved': False}}}}
    job = {'job_id': 'job', 'status': 'COMPLETED', 'generation_mode': 'student_only',
           'exam_id': 'exam', 'workbench_session_id': 'session', 'revision': 1,
           'reference_layout_snapshot': frozen}
    file = {'id': str(uuid5(NAMESPACE_URL, 'zhijuan-generated:job:student:pdf')),
            'kind': 'generated', 'status': 'READY', 'audience': 'student', 'job_id': 'job',
            'template_id': 'job', 'version': 1, 'exam_id': 'exam', 'session_id': 'session',
            'media_type': 'application/pdf'}
    return file, data, job


class GeneratedNativeDraftProjectionTests(unittest.TestCase):
    def test_exact_current_review_file_is_a_draft_without_approval(self):
        file, data, job = fixture()
        self.assertTrue(current_native_draft(file, data, job))
        self.assertEqual(data['state']['workflow']['render_fit_report']['status'], 'REVIEW')
        self.assertFalse(data['state']['workflow']['render_fit_report']['accepted'])

    def test_historical_or_unmatched_identity_snapshot_and_output_remain_unlabelled(self):
        changes = [('file', 'version', 2), ('file', 'id', 'other'), ('file', 'job_id', 'old'),
                   ('job', 'status', 'RUNNING'), ('job', 'generation_mode', 'full'),
                   ('workflow', 'file_job_id', 'old'), ('report', 'source_sha256', 'other'),
                   ('report', 'status', 'FIT'), ('report', 'accepted', True),
                   ('report', 'student_pdf_sha256', None), ('structure', 'version', 4)]
        for target, key, value in changes:
            file, data, job = fixture()
            targets = {'file': file, 'job': job, 'workflow': data['state']['workflow'],
                       'report': data['state']['workflow']['render_fit_report'],
                       'structure': data['state']['structure']}
            targets[target][key] = value
            with self.subTest(target=target, key=key):
                self.assertFalse(current_native_draft(file, data, job))

    def test_render_success_replaces_old_failure_summary_without_promoting_review(self):
        _, session, job = fixture()
        workflow = session['state']['workflow']
        workflow.update(stage='rendering', authorized_spec_revision=1, summary='旧失败',
                        failure_reason='旧原因', failed_stage='rendering')
        session['version'] = 2
        job.update(spec_revision=1, spec_snapshot={'confirmed_template': {}, 'generation_mode': 'student_only'}, slots=[],
                   completed_slots=0, total_slots=0)
        service = Mock(); service.get.return_value = job; service.results.return_value = []
        repo = Mock()
        with patch('services.workbench.generation_reconcile.GenerationJobService.repository', return_value=service), \
             patch('services.workbench.generation_reconcile.TemplateService.get_current_selection', return_value={'x': 1}), \
             patch('services.workbench.generation_reconcile.store_for_exam') as store, \
             patch('services.workbench.student_workflow.render_context', return_value=({}, None)), \
             patch('services.workbench.generation_reconcile.render_generated_artifacts',
                   return_value=([], copy.deepcopy(workflow['render_fit_report']))):
            store.return_value.get_spec_revision.return_value = 1
            self.assertTrue(_render(session, workflow, repo))
        saved = repo.save_workflow.call_args.args[2]
        self.assertNotIn('failure_reason', saved)
        self.assertNotIn('failed_stage', saved)
        self.assertIn('学生试卷文件已生成', saved['summary'])
        self.assertIn('答案与盲解核验未执行', saved['summary'])
        self.assertEqual(saved['render_fit_report']['status'], 'REVIEW')


if __name__ == '__main__':
    unittest.main()
