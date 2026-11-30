"""Teacher route, known-terminal projection and legacy bypass protection."""
import copy
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from pydantic import ValidationError
from services.api.routes.workbench_structure_repair_routes import FailedGenerationRetryRequest, retry_failed_generation
from services.workbench.generation_retry import request_failed_generation_retry, generation_retry_projection
from services.workbench.generation_retry_evidence import assert_safe_paused_resume
from services.exam.job_service import GenerationJobService
from tests.generation_retry_fixtures import fixtures, Repository


class FailedGenerationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.job, self.session, self.native, self.transport = fixtures()
        self.repo = Repository(self.job, self.session)
        self.model_patch = patch('services.api.settings.settings.deepseek_model_id', 'model')
        self.model_patch.start(); self.addCleanup(self.model_patch.stop)

    def test_full_no_candidate_service_path_is_atomic_and_replay_does_not_send_again(self):
        with patch('services.workbench.generation_retry.WorkbenchRepository') as workbench, \
             patch('services.workbench.generation_retry_repository.assert_native_job_snapshot'):
            workbench.return_value.get.return_value = self.session
            resumed = request_failed_generation_retry('s', 8, 'fresh-key', 'j', True,
                                                        repository=self.repo, transport=self.transport)
            self.repo.job = resumed
            replay = request_failed_generation_retry('s', 8, 'fresh-key', 'j', True,
                                                       repository=self.repo, transport=self.transport)
        self.assertEqual(replay, resumed)
        self.transport._request.assert_called_once()
        self.assertEqual(sum('INSERT INTO generation_job_outbox' in sql for sql, _ in self.repo.writes), 1)
        self.assertEqual(resumed['slots'][:2], self.job['slots'][:2])

    def test_projection_requires_real_native_failed_and_frozen_current_context(self):
        before = copy.deepcopy(self.session)
        with patch('services.workbench.generation_retry_repository.assert_native_job_snapshot'):
            projected = generation_retry_projection(self.session, self.job, repository=self.repo, transport=self.transport)
        self.assertTrue(projected['eligible'])
        self.assertEqual(projected['job_version'], 20)
        self.native['status'] = 'running'
        self.assertFalse(generation_retry_projection(self.session, self.job,
                         repository=self.repo, transport=self.transport)['eligible'])
        self.native['status'] = 'failed'
        with patch('services.workbench.generation_retry_repository.assert_native_job_snapshot', side_effect=RuntimeError('changed')):
            self.assertFalse(generation_retry_projection(self.session, self.job,
                             repository=self.repo, transport=self.transport)['eligible'])
        self.assertEqual(self.session, before)
        self.assertEqual(self.repo.writes, [])

    def test_route_requires_true_etag_key_and_passes_explicit_authorization(self):
        for value in ('true', 1, None):
            with self.assertRaises(ValidationError):
                FailedGenerationRetryRequest(generation_job_id='j', authorize_new_call=value)
        with self.assertRaises(ValidationError):
            FailedGenerationRetryRequest(generation_job_id='j', authorize_new_call=True, slot_id='other')
        for version, key, authorize in ((None, 'k', True), ('0', 'k', True), ('8', None, True), ('8', 'k', False)):
            with self.assertRaises(HTTPException) as caught:
                retry_failed_generation('s', FailedGenerationRetryRequest(generation_job_id='j', authorize_new_call=authorize), version, key)
            self.assertEqual(caught.exception.status_code, 422)
        with patch('services.workbench.generation_retry.request_failed_generation_retry') as submit, \
             patch('services.api.routes.workbench_structure_repair_routes._snapshot', return_value={'version': 9}):
            result = retry_failed_generation('s', FailedGenerationRetryRequest(generation_job_id='j', authorize_new_call=True), '"8"', 'key')
        submit.assert_called_once_with('s', 8, 'key', 'j', True)
        self.assertEqual(result, {'version': 9})

    def test_legacy_scoped_resume_cannot_bypass_failed_or_unknown_but_safe_pause_is_allowed(self):
        for status in ('RECONCILING', 'PARTIAL_FAILED', 'RUNNING'):
            with self.assertRaises(ValueError): assert_safe_paused_resume({**self.job, 'status': status})
        paused = {**copy.deepcopy(self.job), 'status': 'PAUSED'}
        with self.assertRaises(ValueError): assert_safe_paused_resume(paused)
        paused['slots'][2].update(status='PENDING', failure=None)
        with self.assertRaises(ValueError): assert_safe_paused_resume(paused)
        paused['run_refs'] = {}
        assert_safe_paused_resume(paused)
        self.repo.job.update(status='RECONCILING')
        self.repo.get = lambda _: self.repo.get_by_job_id('j')
        with patch.object(GenerationJobService, '_repository', self.repo):
            with self.assertRaises(ValueError): GenerationJobService.resume_job('s')
        self.assertEqual(self.repo.writes, [])

    def test_retry_audit_is_not_in_public_job_payload(self):
        self.job['failed_generation_retries'] = [{'prior_runs': [{'run_id': 'run_old'}]}]
        self.assertNotIn('failed_generation_retries', GenerationJobService._public(self.job))


if __name__ == '__main__': unittest.main()
