"""Explicit PARTIAL_FAILED student retry preserves good slots and old accounting."""
import copy
import json
import unittest
from unittest.mock import patch
from services.api.job_attempts import generation_ref, run_record_key
from services.hermes_adapter.http_runner import build_run_body
from services.workbench.generation_retry_evidence import failed_slots, failure_evidence
from services.workbench.generation_retry_repository import admit_failed_generation_retry
from tests.generation_retry_fixtures import fixtures, Repository


class FailedGenerationRetryTests(unittest.TestCase):
    def setUp(self):
        self.job, self.session, self.native, self.transport = fixtures()
        self.proofs = failure_evidence(self.job, {}, self.transport, expected_model='model')

    def admit(self, repo, results=None, proofs=None, key='key', digest='hash'):
        with patch('services.workbench.generation_retry_repository.assert_native_job_snapshot') as frozen:
            result = admit_failed_generation_retry(repo, self.session, self.job, results or {},
                                                     proofs or self.proofs, key, digest)
        frozen.assert_called_once()
        return result

    def test_native_author_failure_proof_is_get_only_and_not_rate_limit_heuristic(self):
        self.transport._request.assert_called_once_with('GET', '/v1/runs/run_bad123456', timeout=2.0)
        self.assertEqual(self.proofs[0]['kind'], 'native_failed_without_output')
        self.assertFalse(self.proofs[0]['cost_known'])
        self.assertNotIn('usage', self.proofs[0])

    def test_explicit_retry_only_fail_gets_new_ref_and_idempotency_identity(self):
        repo = Repository(self.job, self.session)
        before = copy.deepcopy(self.job)
        resumed = self.admit(repo)
        self.assertEqual(resumed['status'], 'QUEUED')
        self.assertEqual(resumed['completed_slots'], 2)
        self.assertEqual(resumed['slots'][:2], before['slots'][:2])
        self.assertEqual(resumed['run_refs'], before['run_refs'])
        self.assertEqual(resumed['activity'], before['activity'])
        bad = resumed['slots'][2]
        self.assertEqual(bad['status'], 'PENDING')
        self.assertEqual(generation_ref('j', bad), 'j:bad:resume:1')
        self.assertEqual(run_record_key(bad, 'author'), 'author:resume:1')
        self.assertIsNone(resumed['tokens_used'])
        self.assertEqual(resumed['usage_status'], 'PARTIAL_UNKNOWN')
        audit = resumed['failed_generation_retries'][0]
        self.assertEqual(audit['prior_runs'][0]['run_id'], 'run_bad123456')
        self.assertEqual(audit['prior_runs'][0]['failure_code'], 'HERMES_FAILED')
        self.assertEqual(audit['prior_runs'][0]['usage'], {})
        self.assertFalse(audit['cost_known'])
        outboxes = [args for sql, args in repo.writes if 'INSERT INTO generation_job_outbox' in sql]
        self.assertEqual(outboxes, [('j', 'dispatch:21')])
        self.assertFalse(any('generation_job_results SET' in sql for sql, _ in repo.writes))
        self.assertEqual(self.job, before)

    def test_metadata_audit_omits_checkpoint_body_and_partial_usage_is_unknown(self):
        from services.workbench.generation_retry_evidence import run_audit
        self.job['run_refs']['bad']['author'].update(checkpoint={'private_marker': 'DO_NOT_COPY'},
            usage={'input_tokens': 3}, output='DO_NOT_COPY', provider_body='DO_NOT_COPY')
        audit = run_audit(self.job, [self.job['slots'][2]])
        self.assertFalse(audit[0]['usage_known'])
        self.assertFalse(audit[0]['cost_known'])
        self.assertNotIn('DO_NOT_COPY', json.dumps(audit))

    def test_unknown_active_nonstudent_partial_or_output_cannot_be_retried(self):
        for status in ('RUNNING', 'QUEUED', 'RECONCILING', 'PAUSED', 'COMPLETED'):
            with self.assertRaises(ValueError): failed_slots({**self.job, 'status': status})
        for changes in ({'status': 'running'}, {'partial': True}, {'completed': True},
                        {'run_id': 'run_other1234'}, {'model': 'other'}, {'output': 'output'}):
            original = self.native.copy(); self.native.update(changes)
            with self.assertRaises(ValueError):
                failure_evidence(self.job, {}, self.transport, expected_model='model')
            self.native.clear(); self.native.update(original)

    def test_frozen_spec_plan_session_job_and_cas_conflicts_do_not_enqueue(self):
        for mutate in (lambda r: r.job.update(version=21),
                       lambda r: r.session.update(version=9),
                       lambda r: r.draft.update(spec_revision=3),
                       lambda r: r.draft.update(blueprint={'plan_hash': 'changed'})):
            repo = Repository(self.job, self.session); mutate(repo)
            with patch('services.workbench.generation_retry_repository.assert_native_job_snapshot'):
                with self.assertRaises(ValueError):
                    admit_failed_generation_retry(repo, self.session, self.job, {}, self.proofs, 'key', 'hash')
            self.assertFalse(any('generation_job_outbox' in sql for sql, _ in repo.writes))
        repo = Repository(self.job, self.session); repo.cas_count = 0
        with self.assertRaises(ValueError): self.admit(repo)
        self.assertFalse(any('generation_job_outbox' in sql for sql, _ in repo.writes))

    def test_same_key_after_queue_replays_and_conflicting_key_body_is_rejected(self):
        repo = Repository(self.job, self.session)
        resumed = self.admit(repo); repo.job = resumed; repo.writes.clear()
        with patch('services.workbench.generation_retry_repository.assert_native_job_snapshot'):
            self.assertEqual(admit_failed_generation_retry(repo, self.session, self.job, {}, self.proofs, 'key', 'hash'), resumed)
            with self.assertRaises(ValueError):
                admit_failed_generation_retry(repo, self.session, self.job, {}, self.proofs, 'key', 'other')
        self.assertEqual(repo.writes, [])

    def test_existing_validator_failed_candidate_is_preserved_and_not_retried(self):
        self.job['slots'][2]['failure'] = None
        self.job['run_refs']['bad']['author'].update(state='completed', native_status='completed',
                                                    native_completed=True, partial=False)
        self.native.update(status='completed', completed=True, output='{"public":{}}')
        result = {'candidate': {'public': {'local_id': 'q3'}}, 'revision': 2,
            'validation': {'overall_status': 'FAIL', 'generation_mode': 'student_only',
                           'revision': {'spec_revision': 2, 'plan_revision': 1, 'question_revision_id': 'j:bad'}}}
        before = copy.deepcopy(result)
        with self.assertRaisesRegex(ValueError, '版本化修订'):
            failure_evidence(self.job, {'bad': result}, self.transport, expected_model='model')
        self.assertEqual(result, before)


if __name__ == '__main__': unittest.main()
