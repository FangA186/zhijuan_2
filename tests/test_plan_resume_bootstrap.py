"""Only a completed bootstrap of the identical source/spec/plan can replace planning task."""
import copy
import unittest
from unittest.mock import Mock
from services.workbench.plan_resume_bootstrap import completed_bootstrap_task
from services.workbench.plan_resume_guard import digest
from tests.plan_resume_fixtures import fixture


class CompletedBootstrapResumeTests(unittest.TestCase):
    def test_full_native_record_source_and_frozen_plan_identity_is_required(self):
        session, draft, _, source, _ = fixture()
        session['state']['native_template'] = {'compiled': 'native'}
        session['state']['task'] = {'id': 'binding', 'status': 'COMPLETED'}
        job = {'native_bootstrap': True, 'status': 'COMPLETED', 'workbench_session_id': 's',
            'template_id': 'template', 'source_revision': source[0],
            'native_source_bundle_hash': digest(source[1]), 'native_frozen_structure': session['state']['structure'],
            'native_frozen_draft': draft, 'frozen_spec_revision': 1,
            'frozen_plan_hash': draft['blueprint']['plan_hash'],
            'native_record_sha256': digest(session['state']['native_template'])}
        conn = Mock()
        conn.execute.return_value.fetchone.return_value = (job,)
        self.assertTrue(completed_bootstrap_task(conn, session, draft, source))
        for patch in [{'status': 'RECONCILING'}, {'native_bootstrap': False},
                      {'frozen_plan_hash': 'changed'}, {'source_revision': 'changed'},
                      {'native_record_sha256': 'changed'}]:
            conn.execute.return_value.fetchone.return_value = ({**job, **patch},)
            self.assertFalse(completed_bootstrap_task(conn, session, draft, source))

    def test_completed_binding_task_can_create_generation_without_replanning(self):
        from services.workbench.plan_resume_repository import admit_plan_resume
        from tests.plan_resume_fixtures import repository
        from unittest.mock import patch
        session, draft, planning, source, job = fixture()
        session['state']['native_template'] = {'compiled': 'native'}
        session['state']['task'] = {'id': 'binding', 'status': 'COMPLETED'}
        bootstrap = {'native_bootstrap': True, 'status': 'COMPLETED', 'workbench_session_id': 's',
            'template_id': 'template', 'source_revision': source[0],
            'native_source_bundle_hash': digest(source[1]), 'native_frozen_structure': session['state']['structure'],
            'native_frozen_draft': draft, 'frozen_spec_revision': 1,
            'frozen_plan_hash': draft['blueprint']['plan_hash'],
            'native_record_sha256': digest(session['state']['native_template'])}
        repo, calls = repository(session, draft, planning, source)
        conn = repo.psycopg.connect.return_value
        execute = conn.execute.side_effect
        def dispatch(sql, args=None):
            if "snapshot->>'job_id'" in sql:
                return Mock(fetchone=Mock(return_value=(bootstrap,)))
            return execute(sql, args)
        conn.execute.side_effect = dispatch
        with patch('services.workbench.plan_resume_repository.freeze_layout', return_value=job['reference_layout_snapshot']):
            result = admit_plan_resume(repo, session, 8, draft, planning, source, job)
        self.assertEqual(result['plan_snapshot']['plan_hash'], draft['blueprint']['plan_hash'])
        self.assertEqual(sum('INSERT INTO generation_job_outbox' in sql for sql, _ in calls), 1)
        self.assertFalse(any('UPDATE generation_exam_state' in sql for sql, _ in calls))
