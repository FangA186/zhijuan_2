"""The real exam router permits only bound local-session generation resume."""
import copy
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from services.api.main import app
from services.exam.job_service import GenerationJobService
from tests.test_generation_pipeline import FakeRepository


class GenerationResumeRouteTests(unittest.TestCase):
    def setUp(self):
        self.repo = FakeRepository()
        self.repo.job = {'job_id': 'generation', 'exam_id': 'session', 'version': 1,
            'status': 'RECONCILING', 'logs': [], 'slots': [{'slot_id': 'done', 'status': 'READY'},
            {'slot_id': 'todo', 'status': 'RECONCILING'}], 'run_refs': {'todo': {'author': {
                'run_id': 'run_unknown', 'state': 'hermes_run_admitted'}}}}
        self.session = {'session_id': 'session', 'exam_id': 'session', 'state': {
            'workflow': {'stage': 'reconciling', 'generation_job_id': 'generation'}}}
        self.path = '/v1/exams/session/generation-jobs/current/resume'
        self.jobs = patch.object(GenerationJobService, '_repository', self.repo)
        self.sessions = patch('services.workbench.repository.WorkbenchRepository.get',
                              side_effect=lambda _: self.session)
        self.repo_ctor = patch('services.workbench.repository.WorkbenchRepository.__init__', return_value=None)
        for patcher in (self.jobs, self.sessions, self.repo_ctor):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = TestClient(app)

    def test_real_route_resumes_bound_job_and_preserves_completed_and_unknown(self):
        before = copy.deepcopy(self.repo.job)
        response = self.client.post(self.path)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['status'], 'QUEUED')
        self.assertEqual(self.repo.dispatches, 1)
        self.assertEqual(self.repo.job['slots'][0], before['slots'][0])
        self.assertEqual(self.repo.job['run_refs'], before['run_refs'])
        self.assertEqual(self.repo.job['slots'][1]['resume_attempt'], 1)

    def test_missing_or_unbound_session_cannot_resume(self):
        for session in (None, {'exam_id': 'another', 'state': {}},
                        {'exam_id': 'session', 'state': {'workflow': {'generation_job_id': 'other'}}}):
            with self.subTest(session=session):
                self.session = session
                self.assertEqual(self.client.post(self.path).status_code, 404)
        self.assertEqual(self.repo.dispatches, 0)

    def test_remote_client_is_rejected(self):
        remote = TestClient(app, client=('203.0.113.10', 1234))
        self.assertEqual(remote.post(self.path).status_code, 403)
        self.assertEqual(self.repo.dispatches, 0)

    def test_other_independent_exam_routes_remain_restricted(self):
        for path in ('/spec', '/generation-jobs/current/pause', '/generation-jobs/current/cancel'):
            with self.subTest(path=path):
                method = self.client.get if path == '/spec' else self.client.post
                self.assertEqual(method('/v1/exams/session' + path).status_code, 404)
        self.assertEqual(self.repo.dispatches, 0)

    def test_current_route_retains_existing_behavior(self):
        self.repo.job['exam_id'] = 'current'
        response = self.client.post('/v1/exams/current/generation-jobs/current/resume')
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.repo.dispatches, 1)
