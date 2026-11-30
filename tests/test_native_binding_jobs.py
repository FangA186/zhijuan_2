"""Admission/adoption atomicity preserves structure/spec/plan and blocks stale results."""
import json
from copy import deepcopy
import unittest
from unittest.mock import patch
from services.workbench.native_binding_jobs import admit_native_binding, save_native_binding
from tests.native_binding_fixtures import fixture, repository


class NativeBindingJobsTests(unittest.TestCase):
    def test_new_structure_version_does_not_reuse_old_rejected_candidate(self):
        job, session, source, draft = fixture()
        old = deepcopy(job); old.update(job_id='old-binding', status='FAILED')
        session['state']['structure']['version'] = 3
        job['native_frozen_structure'] = deepcopy(session['state']['structure'])
        repo, _ = repository(job, session, source, draft, history=[old])
        with patch('services.workbench.native_binding_retry.retry_feedback') as retry:
            admitted = admit_native_binding(repo, session, source, job)
        retry.assert_not_called()
        self.assertNotIn('native_binding_feedback', admitted)
        old['status'] = 'RECONCILING'
        repo, calls = repository(job, session, source, draft, history=[old])
        with self.assertRaisesRegex(ValueError, '活动或未知'):
            admit_native_binding(repo, session, source, job)
        self.assertFalse(any(sql.startswith('INSERT') for sql, _ in calls))

    def test_admission_same_transaction_only_job_outbox_task_message(self):
        job, session, source, draft = fixture()
        repo, calls = repository(job, session, source, draft)
        admit_native_binding(repo, session, source, job)
        self.assertEqual(sum('INSERT INTO generation_job_outbox' in sql for sql, _ in calls), 1)
        self.assertFalse(any('UPDATE generation_exam_state' in sql or 'UPDATE exam_template_document_sources' in sql for sql, _ in calls))
        state = json.loads(next(args[0] for sql, args in calls if 'UPDATE workbench_sessions' in sql))
        self.assertEqual(state['structure'], session['state']['structure'])
        self.assertEqual(state['workflow'], session['state']['workflow'])

    def test_active_unknown_and_raced_session_block_all_inserts(self):
        for status in ['QUEUED', 'RUNNING', 'RECONCILING', 'UNKNOWN', 'TIMED_OUT', 'PAUSED', 'unrecognized']:
            job, session, source, draft = fixture()
            repo, calls = repository(job, session, source, draft, history=[{'status': status}])
            with self.assertRaises(ValueError):
                admit_native_binding(repo, session, source, job)
            self.assertFalse(any(sql.startswith('INSERT') for sql, _ in calls))
        repo, calls = repository(job, session, source, draft, changed=True)
        with self.assertRaises(ValueError): admit_native_binding(repo, session, source, job)

    def test_adoption_only_changes_native_and_task_with_full_job_cas(self):
        job, session, source, draft = fixture('RUNNING')
        repo, calls = repository(job, session, source, draft)
        with patch('services.workbench.native_template_workflow.native_source', return_value=b'original'):
            result = save_native_binding(repo, job, {'manifest': 'compiled'})
        self.assertEqual(result['status'], 'COMPLETED')
        state = json.loads(next(args[0] for sql, args in calls if 'UPDATE workbench_sessions' in sql))
        self.assertEqual(state['structure'], session['state']['structure'])
        self.assertEqual(state['workflow'], session['state']['workflow'])
        self.assertEqual(state['native_template'], {'manifest': 'compiled'})
        self.assertFalse(any('UPDATE generation_exam_state' in sql or 'UPDATE exam_template_document_sources' in sql for sql, _ in calls))

    def test_changed_session_blocks_adoption_and_no_writes(self):
        job, session, source, draft = fixture('RUNNING')
        repo, calls = repository(job, session, source, draft, changed=True)
        with self.assertRaises(ValueError): save_native_binding(repo, job, {'manifest': 'compiled'})
        self.assertFalse(any(sql.startswith('UPDATE') for sql, _ in calls))
