"""Bootstrap admission binds frozen context and never calls any runtime itself."""
import unittest
from unittest.mock import Mock, patch
from services.workbench.native_binding_service import request_native_binding
from tests.native_binding_fixtures import fixture, repository


class NativeBindingServiceTests(unittest.TestCase):
    def test_service_freezes_structure_spec_plan_source_and_one_call(self):
        old, session, source, draft = fixture()
        repo, calls = repository(old, session, source, draft)
        jobs = Mock(find_request_key=Mock(return_value=None))
        from services.template_documents.jobs import ParseJobRepository
        jobs.new_job.side_effect = ParseJobRepository.new_job
        with patch('services.workbench.native_binding_service.ParseJobRepository', return_value=jobs), \
             patch('services.workbench.native_binding_service.WorkbenchRepository', return_value=Mock(get=Mock(return_value=session))), \
             patch('services.workbench.native_template_workflow.native_source', return_value=b'original'), \
             patch('services.workbench.native_binding_jobs.admit_native_binding', side_effect=lambda *args: args[-1]):
            job = request_native_binding('session', 8, 'new-key', True, repository=repo)
        self.assertEqual(job['native_frozen_structure'], session['state']['structure'])
        self.assertEqual(job['native_frozen_draft'], draft)
        self.assertEqual(job['frozen_plan_hash'], 'plan-hash')
        self.assertEqual(job['max_calls'], 1)
        self.assertFalse(job['reconcile_auto_poll'])
        self.assertNotEqual(job['job_id'], old['job_id'])
        self.assertFalse(any(sql.startswith(('INSERT', 'UPDATE')) for sql, _ in calls))

    def test_no_authority_or_prior_different_identity_rejects(self):
        with self.assertRaises(ValueError): request_native_binding('session', 8, 'key', False)
        jobs = Mock(find_request_key=Mock(return_value={'request_hash': 'wrong'}))
        with patch('services.workbench.native_binding_service.ParseJobRepository', return_value=jobs):
            with self.assertRaises(ValueError):
                request_native_binding('session', 8, 'key', True, repository=Mock())

    def test_legacy_reconcile_dispatches_only_explicit_get_and_never_old_save(self):
        from services.template_documents.reconciliation import _reconcile_locked
        job, _, _, _ = fixture('RECONCILING')
        jobs = Mock(get=Mock(return_value=job))
        with patch('services.workbench.native_binding_worker.run_native_binding', return_value=job) as run, \
             patch('services.template_documents.reconciliation._reconcile_structure') as old:
            self.assertEqual(_reconcile_locked('binding', jobs, None, 5, False), job)
            run.assert_not_called()
            self.assertEqual(_reconcile_locked('binding', jobs, None, 5, True), job)
            self.assertTrue(run.call_args.kwargs['reconcile'])
            old.assert_not_called()
