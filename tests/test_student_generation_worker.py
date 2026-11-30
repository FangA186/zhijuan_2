"""Frozen student job wiring through the existing worker and event fencing, offline."""
import copy
import unittest
from unittest.mock import patch

from services.api.job_run_events import apply_run_event
from services.worker.jobs import run_job
from tests.test_student_generation import PUBLIC, SPEC, SLOT, Adapter


class Repo:
    def __init__(self):
        self.saved = None
        self.job = {'job_id': 'job1', 'exam_id': 'current', 'version': 1, 'status': 'QUEUED',
                    'started_at': None, 'generation_mode': 'student_only',
                    'spec_snapshot': {'generation_mode': 'student_only'}, 'spec_revision': 1, 'revision': 1,
                    'slots': [{'slot_id': 'slot_q01', 'order': 1, 'status': 'PENDING'}], 'logs': []}
    def get_by_job_id(self, job_id):
        return copy.deepcopy(self.job)
    def get(self, exam_id):
        return copy.deepcopy(self.job)
    def results(self, job_id):
        return []
    def replace(self, job, expected):
        if self.job['version'] != expected:
            raise RuntimeError('Stale version')
        self.job = copy.deepcopy(job)
        self.job['version'] += 1
        return copy.deepcopy(self.job)
    def record_run_event(self, job_id, slot_id, expected, event):
        if self.job['version'] != expected:
            raise RuntimeError('Stale version')
        apply_run_event(self.job, self.job['slots'][0], event)
        self.job['version'] += 1
        return self.job['version']
    def complete_slot(self, job_id, slot_id, expected, candidate, validation):
        if self.job['version'] != expected:
            raise RuntimeError('Stale version')
        self.saved = copy.deepcopy(candidate)
        self.job['slots'][0]['status'] = 'REVIEW_REQUIRED'
        self.job['version'] += 1


def json_payload(value):
    import json
    return json.dumps(value, ensure_ascii=False)


class StudentWorkerTests(unittest.TestCase):
    def test_student_only_mode_and_terminal_usage_survive_existing_worker(self):
        repo = Repo()
        def generate(local_id, exam_id, **kwargs):
            self.assertEqual(kwargs['generation_mode'], 'student_only')
            self.assertEqual(kwargs['spec']['generation_mode'], 'student_only')
            ref = kwargs['task_refs']['author']
            for event in ({'event': 'phase_started'},
                          {'event': 'hermes_run_admitted', 'run_id': 'run_student'},
                          {'event': 'completed', 'run_id': 'run_student', 'native_status': 'completed',
                           'native_completed': True, 'partial': False, 'output_valid': True,
                           'usage': {'input_tokens': 10, 'output_tokens': 4, 'total_tokens': 14}}):
                kwargs['run_event']({'phase': 'author', 'attempt': 0, 'task_ref': ref, **event})
            return {'candidate': {'public': PUBLIC},
                    'validation': {'overall_status': 'REVIEW', 'answer_verification': 'NOT_RUN'}}
        run_job('job1', repository=repo, generate=generate)
        self.assertEqual(repo.saved, {'public': PUBLIC})
        self.assertEqual(repo.job['status'], 'COMPLETED')
        self.assertEqual(repo.job['slots'][0]['status'], 'REVIEW_REQUIRED')
        self.assertEqual(repo.job['tokens_used'], 14)
        self.assertEqual(set(repo.job['run_refs']['slot_q01']), {'author'})

    def test_worker_uses_actual_question_service_student_pipeline(self):
        repo = Repo()
        repo.job['spec_snapshot'] = {**SPEC, 'generation_mode': 'student_only'}
        repo.job['slots'][0].update(SLOT)
        adapter = Adapter([{'public': {**PUBLIC, 'order': 1}}])
        with patch('services.exam.question_service.QuestionService.get_adapter', return_value=adapter), \
             patch('services.exam.question_generation.validate_spec') as validate_spec, \
             patch('services.exam.question_generation.frozen_template_context', return_value={}), \
             patch('services.exam.question_generation.validate_generation_slot'), \
             patch('services.exam.question_generation.reference_text_for_originality', return_value=['不同参考材料']):
            run_job('job1', repository=repo)
        validate_spec.assert_called_once_with(repo.job['spec_snapshot'], require_scope_confirmation=True)
        self.assertEqual([request.role for request in adapter.calls], ['student_author'])
        self.assertEqual(repo.saved, {'public': {**PUBLIC, 'order': 1}})
        self.assertEqual(repo.job['slots'][0]['status'], 'REVIEW_REQUIRED')
        self.assertEqual(repo.job['status'], 'COMPLETED')
        self.assertNotIn('private', json_payload(adapter.calls[0].input_payload))

    def test_mode_mismatch_is_rejected_before_admission_or_mutation(self):
        repo = Repo()
        repo.job['generation_mode'] = 'full'
        def generate(*args, **kwargs):
            self.fail('No model admission permitted for a mismatched mode')
        with self.assertRaises(ValueError):
            run_job('job1', repository=repo, generate=generate)
        self.assertEqual(repo.job['status'], 'QUEUED')
        self.assertEqual(repo.job['version'], 1)
        self.assertIsNone(repo.saved)


if __name__ == '__main__':
    unittest.main()
