"""Local-only bootstrap authorization, private candidates never returned by transport."""
import unittest
from unittest.mock import patch, Mock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.api.routes import workbench_native_binding_routes as routes


class NativeBindingRouteTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI(); app.include_router(routes.router)
        self.client = TestClient(app)
        self.url = '/v1/workbench/sessions/s/native-binding'
        self.headers = {'If-Match': '"8"', 'Idempotency-Key': 'key'}

    def test_only_strict_authorization_and_headers(self):
        self.assertEqual(self.client.post(self.url, json={'authorize_model': True}).status_code, 428)
        for body in [{'authorize_model': 'true'}, {'authorize_model': True, 'proposal': {}}]:
            self.assertEqual(self.client.post(self.url, json=body, headers=self.headers).status_code, 422)
        with patch.object(routes, 'request_native_binding') as admit, \
             patch.object(routes, 'snapshot', return_value={'task': {'status': 'QUEUED'}}):
            response = self.client.post(self.url, json={'authorize_model': True}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(admit.call_args.args, ('s', 8, 'key', True))

    def test_get_does_not_reconcile_by_default_and_explicit_query_is_get_only(self):
        job = {'native_bootstrap': True, 'workbench_session_id': 's'}
        with patch('services.template_documents.jobs.ParseJobRepository',
                   return_value=Mock(get=Mock(return_value=job))) as repo, \
             patch('services.workbench.native_binding_worker.run_native_binding') as reconcile, \
             patch.object(routes, 'snapshot', return_value={'task': {'status': 'RECONCILING'}}):
            url = self.url + '/binding'
            self.assertEqual(self.client.get(url).status_code, 200)
            reconcile.assert_not_called()
            self.assertEqual(self.client.get(url + '?reconcile=true').status_code, 200)
            self.assertTrue(reconcile.call_args.kwargs['reconcile'])

    def test_remote_client_cannot_submit_model_authority(self):
        with TestClient(self.client.app, client=('192.0.2.1', 999)) as remote, \
             patch.object(routes, 'request_native_binding') as admit:
            self.assertEqual(remote.post(self.url, json={'authorize_model': True},
                                         headers=self.headers).status_code, 403)
            admit.assert_not_called()

    def test_dispatch_bootstrap_precedes_general_template_parser(self):
        from services.worker.workbench_dispatch import dispatch_workbench_job
        with patch('services.workbench.native_binding_worker.run_native_binding') as bootstrap, \
             patch('services.workbench.structure_worker.run_structure_parse_job') as parser:
            self.assertTrue(dispatch_workbench_job('b', {'job_kind': 'template_parse',
                'output_mode': 'structure_only', 'native_bootstrap': True}, Mock()))
        bootstrap.assert_called_once(); parser.assert_not_called()
