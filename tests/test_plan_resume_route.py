"""Local-only explicit continuation validates authority, ETag and idempotency headers."""
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.api.routes import workbench_plan_resume_routes as routes
from services.workbench.repository import WorkbenchConflict


class PlanResumeRouteTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(routes.router)
        self.client = TestClient(app)
        self.url = '/v1/workbench/sessions/s/resume-generation-from-plan'
        self.body = {'plan_job_id': 'planning', 'plan_hash': 'a'*64,
                     'layout_mode': 'native', 'authorize_generation': True}
        self.headers = {'If-Match': '"8"', 'Idempotency-Key': 'request-key'}

    def test_valid_request_returns_snapshot_without_planning(self):
        with patch.object(routes, 'resume_generation_from_plan') as resume, \
             patch.object(routes, 'snapshot', return_value={'session_id': 's'}):
            response = self.client.post(self.url, json=self.body, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(resume.call_args.args, ('s', 8, 'request-key', 'planning',
                                                'a'*64, 'native', True))

    def test_missing_headers_bool_coercion_extra_fields_and_standard_are_rejected(self):
        self.assertEqual(self.client.post(self.url, json=self.body).status_code, 428)
        with patch.object(routes, 'resume_generation_from_plan') as resume:
            for changes in [{'authorize_generation': 'true'}, {'layout_mode': 'standard'},
                            {'extra': 'not-allowed'}]:
                response = self.client.post(self.url, json={**self.body, **changes}, headers=self.headers)
                self.assertEqual(response.status_code, 422)
            resume.assert_not_called()

    def test_cas_failure_is_412_and_ambiguous_submission_never_claims_failure(self):
        for error, expected in [(WorkbenchConflict('changed'), 412),
                                (ValueError('layout not ready'), 409), (RuntimeError('unknown'), 503)]:
            with patch.object(routes, 'resume_generation_from_plan', side_effect=error):
                self.assertEqual(self.client.post(self.url, json=self.body,
                                                 headers=self.headers).status_code, expected)

    def test_remote_client_cannot_authorize(self):
        with TestClient(self.client.app, client=('192.0.2.1', 1234)) as remote, \
             patch.object(routes, 'resume_generation_from_plan') as resume:
            self.assertEqual(remote.post(self.url, json=self.body, headers=self.headers).status_code, 403)
            resume.assert_not_called()
