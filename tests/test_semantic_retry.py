"""Explicit semantic retry preserves unknown cost and admits only a new business run."""
import copy
import json
import unittest
from unittest.mock import patch
from services.workbench.semantic_retry_evidence import native_failure_evidence, abandoned_semantic_job, blocking_semantic_jobs
from services.workbench.semantic_retry_repository import admit_semantic_retry
from tests.semantic_retry_fixtures import fixtures, FakeJobs


class SemanticRetryTests(unittest.TestCase):
    def setUp(self):
        self.old, self.state, self.bundle, self.new, self.native, self.agent = fixtures()
        self.evidence = native_failure_evidence(self.old, 's', self.bundle, self.agent)

    def admit(self, jobs):
        with patch('services.workbench.semantic_retry_repository.freeze_native', return_value={'digest': 'frozen'}):
            return admit_semantic_retry(jobs, self.new, self.old, self.state, self.evidence)

    def test_native_failed_proof_is_get_only_and_bound(self):
        self.agent.adapter.get_terminal.assert_called_once_with('run_old123456', timeout=2.0)
        self.assertEqual(self.evidence['model'], 'm')
        self.assertFalse(self.evidence['cost_known'])

    def test_pending_partial_wrong_model_output_or_usage_cannot_authorize_retry(self):
        for change in ({'status': 'running'}, {'status': 'completed'}, {'partial': True},
                       {'interrupted': True}, {'model': 'other'}, {'run_id': 'run_other'},
                       {'output': 'output'}, {'usage': {}}, {'completed': True}):
            original = self.native.copy()
            self.native.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                native_failure_evidence(self.old, 's', self.bundle, self.agent)
            self.native.clear(); self.native.update(original)
        for change in ({'status': 'QUEUED'}, {'status': 'RUNNING'}, {'max_calls': 2},
                       {'run_ids': ['run_old123456', 'run_other']}, {'semantic_proposal': {'x': 1}}):
            with self.assertRaises(ValueError):
                native_failure_evidence({**self.old, **change}, 's', self.bundle, self.agent)

    def test_atomic_new_job_preserves_old_unknown_status_usage_error_and_run(self):
        jobs = FakeJobs(self.old, self.state, self.bundle)
        result = self.admit(jobs)
        old_update = next(args for sql, args in jobs.writes if sql.startswith('UPDATE generation_jobs'))
        abandoned = json.loads(old_update[0])
        for key in ('status', 'usage', 'usage_status', 'error', 'error_code', 'hermes_run_id', 'run_ids'):
            self.assertEqual(abandoned[key], self.old[key])
        self.assertEqual(abandoned['status'], 'RECONCILING')
        self.assertEqual(abandoned['superseded_by'], 'new')
        self.assertTrue(abandoned['stop_requested'])
        self.assertEqual(abandoned['cost_reconciliation'], 'pending_unknown')
        self.assertEqual(result['job_id'], 'new')
        self.assertEqual(sum('generation_job_outbox' in sql for sql, _ in jobs.writes), 1)
        self.assertFalse(any('reservations' in sql for sql, _ in jobs.writes))
        self.assertTrue(abandoned_semantic_job(abandoned, [abandoned, self.new]))
        self.assertEqual(blocking_semantic_jobs([abandoned, {**self.new, 'status': 'FAILED'}]), [])

    def test_other_active_or_unknown_job_blocks_even_with_explicit_authorization(self):
        for status in ('QUEUED', 'RUNNING', 'RECONCILING', 'UNKNOWN'):
            jobs = FakeJobs(self.old, self.state, self.bundle,
                            rows=[self.old, {**self.old, 'job_id': 'other', 'status': status}])
            with self.assertRaises(ValueError): self.admit(jobs)
            self.assertEqual(jobs.writes, [])

    def test_concurrent_job_session_source_or_frozen_changes_block(self):
        jobs = FakeJobs(self.old, self.state, self.bundle)
        jobs.job['version'] += 1
        with self.assertRaises(ValueError): self.admit(jobs)
        self.assertEqual(jobs.writes, [])
        jobs = FakeJobs(self.old, self.state, self.bundle)
        jobs.state['task']['id'] = 'other'
        with self.assertRaises(ValueError): self.admit(jobs)
        self.assertEqual(jobs.writes, [])
        jobs = FakeJobs(self.old, self.state, self.bundle)
        with patch('services.workbench.semantic_retry_repository.freeze_native', return_value={'digest': 'changed'}):
            with self.assertRaises(ValueError):
                admit_semantic_retry(jobs, self.new, self.old, self.state, self.evidence)
        self.assertEqual(jobs.writes, [])

    def test_cas_failure_rolls_back_before_outbox_and_idempotency_returns_prior(self):
        jobs = FakeJobs(self.old, self.state, self.bundle); jobs.cas_count = 0
        with self.assertRaises(ValueError): self.admit(jobs)
        self.assertFalse(any('INSERT' in sql for sql, _ in jobs.writes))
        jobs = FakeJobs(self.old, self.state, self.bundle, prior=(self.new,))
        self.assertEqual(self.admit(jobs), self.new)
        self.assertEqual(jobs.writes, [])
        jobs.prior = ({**self.new, 'request_hash': 'other'},)
        with self.assertRaises(ValueError): self.admit(jobs)

    def test_flag_without_reciprocal_audit_does_not_exempt_unknown_ancestor(self):
        old = {**self.old, 'superseded_by': 'new', 'stop_requested': True,
               'cost_reconciliation': 'pending_unknown', 'semantic_abandonment_evidence': self.evidence}
        for new in ({**self.new, 'supersedes_job_id': 'other'},
                    {**self.new, 'semantic_retry_authorization': {'authorize_new_call': False}},
                    {**self.new, 'workbench_session_id': 'other'}):
            self.assertFalse(abandoned_semantic_job(old, [old, new]))
        self.assertEqual(blocking_semantic_jobs([old]), [old])


if __name__ == '__main__': unittest.main()
