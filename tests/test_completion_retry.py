"""Completion retry: only a terminal known failure may reuse the frozen request."""
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from services.workbench.completion_retry import (completion_retry_eligibility,
                                                request_completion_retry)

REQUEST = {'structure': {'template_id': 't', 'version': 2}, 'args': {'changes': {'total_score_x100': 15000}},
           'teacher_text': '确认要求并继续生成。', 'requirements': '要求A'}


def make_job(**changes):
    job = {'job_id': 'completion-1', 'session_id': 's', 'exam_id': 'e', 'job_kind': 'workbench_message',
           'status': 'FAILED', 'error': 'TEMPLATE_COMPLETION_RECONCILE_TIMEOUT',
           'diagnostic_code': 'TEMPLATE_COMPLETION_RECONCILE_TIMEOUT', 'base_spec_revision': 3,
           'template_completion': copy.deepcopy(REQUEST), 'version': 12}
    job.update(changes)
    return job


def make_session(**changes):
    session = {'session_id': 's', 'exam_id': 'e', 'version': 8,
               'state': {'task': {'id': 'completion-1', 'status': 'FAILED'},
                         'structure': copy.deepcopy(REQUEST['structure'])}}
    session.update(changes)
    return session


class FakeRepo:
    def __init__(self, job, session, revision=3):
        self.job, self.session, self.revision = job, session, revision
        self.dsn, self.admitted = 'offline', []
        self.psycopg = MagicMock()
        conn = MagicMock()

        def execute(sql, args=None):
            if 'generation_exam_state' in sql:
                return SimpleNamespace(fetchone=lambda: ({'spec_revision': self.revision},))
            return SimpleNamespace(fetchone=lambda: None)
        conn.execute.side_effect = execute
        self.psycopg.connect.return_value.__enter__.return_value = conn

    def get_by_job_id(self, job_id):
        return copy.deepcopy(self.job) if job_id == self.job['job_id'] else None

    def admit_message(self, *args, **kwargs):
        self.admitted.append((args, kwargs))
        return {'session_id': args[0], 'version': args[1] + 1}


class EligibilityTests(unittest.TestCase):
    def test_only_current_terminal_known_completion_failure_is_eligible(self):
        self.assertTrue(completion_retry_eligibility(make_job(), make_session())['eligible'])
        for status in ('QUEUED', 'RUNNING', 'RECONCILING', 'COMPLETED', 'CANCELLED'):
            self.assertFalse(completion_retry_eligibility(make_job(status=status), make_session())['eligible'])
        for error, diagnostic in (('CONFLICT', 'CONFLICT'), ('', ''), ('BOOM', None), (None, None)):
            job = make_job(error=error, diagnostic_code=diagnostic)
            self.assertFalse(completion_retry_eligibility(job, make_session())['eligible'])
        self.assertFalse(completion_retry_eligibility(make_job(stop_requested=True), make_session())['eligible'])

    def test_changed_structure_or_task_is_not_eligible(self):
        other = copy.deepcopy(REQUEST['structure'])
        other['version'] = 3
        changed = make_session(state={'task': {'id': 'completion-1'}, 'structure': other})
        self.assertFalse(completion_retry_eligibility(make_job(), changed)['eligible'])
        moved = make_session(state={'task': {'id': 'other'}, 'structure': copy.deepcopy(REQUEST['structure'])})
        self.assertFalse(completion_retry_eligibility(make_job(), moved)['eligible'])
        # A projection without a session still reports the terminal fact, but the
        # submission path always rechecks the session.
        self.assertTrue(completion_retry_eligibility(make_job())['eligible'])

    def test_projection_excludes_raw_content(self):
        result = completion_retry_eligibility(make_job(), make_session())
        self.assertEqual(set(result), {'eligible', 'job_id', 'error_code', 'reason'})
        self.assertNotIn('要求A', str(result))


class RequestTests(unittest.TestCase):
    def admit(self, repo, session=None, **kwargs):
        with patch('services.workbench.completion_retry.WorkbenchRepository',
                   return_value=SimpleNamespace(get=lambda _: session or make_session())):
            return request_completion_retry('s', 8, 'key-1', 'completion-1', True, repository=repo, **kwargs)

    def test_reuses_frozen_request_and_leaves_the_failed_job_untouched(self):
        job = make_job()
        repo = FakeRepo(job, make_session())
        before = copy.deepcopy(job)
        self.admit(repo)
        args, kwargs = repo.admitted[0]
        self.assertEqual(args[0], 's')
        self.assertEqual(args[1], 8)
        self.assertTrue(args[2].startswith('completion-retry:key-1'))
        self.assertEqual(kwargs['template_completion'], REQUEST)
        self.assertIsNot(kwargs['template_completion'], REQUEST)
        self.assertEqual(job, before)

    def test_explicit_authorization_version_and_fresh_requirements_are_required(self):
        repo = FakeRepo(make_job(), make_session())
        with self.assertRaises(ValueError):
            request_completion_retry('s', 8, 'key-1', 'completion-1', False, repository=repo)
        with self.assertRaises(ValueError):
            request_completion_retry('s', 7, 'key-1', 'completion-1', True, repository=repo)
        stale = FakeRepo(make_job(), make_session(), revision=4)
        with self.assertRaises(ValueError):
            self.admit(stale)
        self.assertEqual(stale.admitted, [])
        self.assertEqual(repo.admitted, [])

    def test_unusable_states_and_foreign_jobs_are_rejected_before_admission(self):
        for changes in ({'status': 'RECONCILING'}, {'job_kind': 'planning'}, {'session_id': 'other'},
                        {'diagnostic_code': 'CONFLICT', 'error': 'CONFLICT'}, {'stop_requested': True}):
            repo = FakeRepo(make_job(**changes), make_session())
            with self.assertRaises(ValueError):
                self.admit(repo)
            self.assertEqual(repo.admitted, [])

if __name__ == '__main__':
    unittest.main()
