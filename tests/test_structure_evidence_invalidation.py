"""Current workflow evidence is bound to current structure/native semantic versions."""
import copy
import json
import unittest
from unittest.mock import Mock
from tests.test_workbench_unified_upload import Connection
from services.workbench.repository import WorkbenchRepository
from services.workbench.snapshot import _workflow_projection
from services.workbench.structure_evidence import native_report_binding, project_current_workflow_evidence


class StructureEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.structure = {'template_id': 't', 'version': 4}
        self.native = {'manifest': {'source_sha256': 'source4', 'manifest_digest': 'manifest4'},
                       'semantic_profile': {'version': 2, 'digest': 'profile4'}}
        self.state = {'structure': self.structure, 'native_template': self.native, 'task': {'id': 'job4'}}
        self.report = {**native_report_binding(self.structure, self.native), 'status': 'REVIEW',
                       'student_pdf_sha256': 'pdf4', 'accepted': False}

    def test_save_structure_clears_old_checks_but_keeps_draft_and_files(self):
        old = {**self.state, 'workflow': {'stage': 'completed', 'draft': {'title': 'draft'},
            'render_fit_report': {'manifest_digest': 'old'}, 'requires_teacher_review': True,
            'review_item_count': 26, 'file_job_id': 'oldjob', 'confirmed_template': {'id': 'old'},
            'authorization': 'old', 'generation_job_id': 'oldjob', 'plan_id': 'oldplan',
            'failed_stage': 'rendering', 'failure_reason': 'old failure', 'authorized_spec_revision': 1}}
        before = copy.deepcopy(old)
        connection = Connection([(43, old, 'current')])
        jobs = Mock(dsn='offline', psycopg=Mock(connect=Mock(return_value=connection)))
        WorkbenchRepository(jobs).save_structure('s', 43, self.structure, [], native_template=self.native)
        stored = json.loads(next(args[0] for sql, args in connection.calls if sql.startswith('UPDATE workbench_sessions')))
        workflow = stored['workflow']
        self.assertEqual(workflow['stage'], 'specification')
        self.assertEqual(workflow['draft'], {'title': 'draft'})
        for key in ('render_fit_report', 'requires_teacher_review', 'review_item_count', 'file_job_id',
                    'confirmed_template', 'authorization', 'plan_id', 'generation_job_id',
                    'failed_stage', 'failure_reason', 'authorized_spec_revision'):
            self.assertNotIn(key, workflow)
        self.assertFalse(any('DELETE' in sql or 'workbench_files' in sql for sql, _ in connection.calls))
        self.assertEqual(old, before)

    def test_already_saved_stale_report_hidden_without_mutation(self):
        raw = {'stage': 'specification', 'render_fit_report': {**self.report, 'manifest_digest': 'old'},
               'requires_teacher_review': True, 'review_item_count': 26, 'generation_mode': 'student_only'}
        before = copy.deepcopy((raw, self.state))
        projected = _workflow_projection(raw, self.state)
        self.assertNotIn('render_fit_report', projected)
        self.assertNotIn('review_item_count', projected)
        self.assertNotIn('requires_teacher_review', projected)
        self.assertEqual(projected['generation_mode'], 'student_only')
        self.assertEqual((raw, self.state), before)

    def test_each_binding_mismatch_and_missing_profile_evidence_is_stale(self):
        for key in ('source_sha256', 'manifest_digest', 'structure_version', 'semantic_profile_digest'):
            for report in ({**self.report, key: 'other'}, {k: v for k, v in self.report.items() if k != key}):
                projected = project_current_workflow_evidence({'render_fit_report': report}, self.state)
                self.assertNotIn('render_fit_report', projected)

    def test_matching_current_report_and_new_explicit_report_remain_visible(self):
        raw = {'stage': 'completed', 'render_fit_report': self.report, 'requires_teacher_review': True,
               'review_item_count': 3}
        projected = _workflow_projection(raw, self.state)
        self.assertEqual(projected['render_fit_report'], self.report)
        self.assertEqual(projected['review_item_count'], 3)
        connection = Connection([(43, self.state, 'current')])
        jobs = Mock(dsn='offline', psycopg=Mock(connect=Mock(return_value=connection)))
        WorkbenchRepository(jobs).save_structure('s', 43, self.structure, [], native_template=self.native,
                                                render_fit_report=self.report)
        stored = json.loads(next(args[0] for sql, args in connection.calls if sql.startswith('UPDATE workbench_sessions')))
        self.assertEqual(stored['workflow']['render_fit_report'], self.report)

    def test_non_native_workflow_projection_retains_existing_behavior(self):
        raw = {'stage': 'completed', 'render_fit_report': {'status': 'PREVIEW'}}
        self.assertEqual(_workflow_projection(raw, {'structure': {'version': 1}}), raw)


if __name__ == '__main__': unittest.main()
