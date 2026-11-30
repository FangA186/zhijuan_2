"""Explicit resume retries only unfinished slots and retains old UNKNOWN runs."""
import copy
import unittest
from unittest.mock import patch

from services.api.job_attempts import generation_ref
from services.api.job_run_events import apply_run_event, settled_token_total
from services.exam.job_service import GenerationJobService
from tests.test_generation_pipeline import FakeRepository


class GenerationResumeAttemptTests(unittest.TestCase):
    def setUp(self):
        self.repo = FakeRepository()
        self.repo.job = {'job_id': 'job', 'exam_id': 'exam', 'version': 1,
            'status': 'RECONCILING', 'logs': [], 'started_at': None,
            'spec_revision': 1, 'revision': 1, 'spec_snapshot': {}, 'plan_snapshot': {},
            'slots': [{'slot_id': 'ready', 'order': 1, 'status': 'READY'},
                      {'slot_id': 'unfinished', 'order': 2, 'status': 'RECONCILING', 'repair_attempt': 1},
                      {'slot_id': 'remaining', 'order': 3, 'status': 'PENDING'}],
            'run_refs': {'unfinished': {'author': {'task_ref': 'job:unfinished:author',
                'state': 'hermes_run_admitted', 'run_id': 'run_unknown'}}}}
        self.before = copy.deepcopy(self.repo.job)

    def resume(self):
        with patch.object(GenerationJobService, '_repository', self.repo):
            return GenerationJobService.resume_job('exam')

    def test_resume_preserves_ready_and_old_run_audit(self):
        self.assertEqual(self.resume()['status'], 'QUEUED')
        self.assertEqual(self.repo.job['slots'][0], self.before['slots'][0])
        self.assertEqual(self.repo.job['run_refs'], self.before['run_refs'])
        self.assertEqual(self.repo.job['slots'][1]['resume_attempt'], 1)
        self.assertNotIn('repair_attempt', self.repo.job['slots'][1])
        self.assertEqual(self.repo.dispatches, 1)
        with self.assertRaises(ValueError): self.resume()
        self.assertEqual(self.repo.dispatches, 1)

    def test_new_attempt_has_new_reference_and_rejects_old_receipt(self):
        self.resume()
        job, slot = self.repo.job, self.repo.job['slots'][1]
        ref = generation_ref(job['job_id'], slot) + ':author'
        self.assertEqual(ref, 'job:unfinished:resume:1:author')
        apply_run_event(job, slot, {'event': 'phase_started', 'phase': 'author', 'task_ref': ref})
        apply_run_event(job, slot, {'event': 'hermes_run_admitted', 'phase': 'author', 'task_ref': ref,
                                   'run_id': 'run_new'})
        with self.assertRaisesRegex(ValueError, 'Unexpected task reference'):
            apply_run_event(job, slot, {'event': 'completed', 'phase': 'author',
                'task_ref': 'job:unfinished:author', 'run_id': 'run_unknown'})
        self.assertEqual(job['run_refs']['unfinished']['author']['run_id'], 'run_unknown')
        self.assertEqual(job['run_refs']['unfinished']['author:resume:1']['run_id'], 'run_new')
        job['status'] = 'COMPLETED'
        self.assertIsNone(settled_token_total(job))

    def test_worker_uses_new_reference_and_never_repeats_completed_slot(self):
        from services.worker.jobs import run_job
        self.resume()
        self.repo.get_by_job_id = lambda _: self.repo.get('exam')
        calls = []
        def complete(job_id, slot_id, version, candidate, validation):
            job = self.repo.get('exam')
            next(s for s in job['slots'] if s['slot_id'] == slot_id)['status'] = 'READY'
            self.repo.replace(job, version)
        self.repo.complete_slot = complete
        def generate(local_id, exam_id, **kwargs):
            calls.append(local_id)
            self.assertIn(':resume:1:author', kwargs['task_refs']['author'])
            self.assertIn(':resume:1', kwargs['slot']['question_revision_id'])
            return {'candidate': {}, 'validation': {'overall_status': 'PASS'}}
        run_job('job', repository=self.repo, generate=generate)
        self.assertEqual(calls, ['q02', 'q03'])
        self.assertEqual(self.repo.job['slots'][0], self.before['slots'][0])
        self.assertEqual(self.repo.job['run_refs'], self.before['run_refs'])
