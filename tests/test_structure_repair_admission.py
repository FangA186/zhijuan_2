"""Transport/idempotency/terminal checks never submit a model call themselves."""
import unittest
from unittest.mock import Mock, patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.api.routes.workbench_structure_repair_routes import router
from services.workbench.structure_repair import request_repair


class StructureRepairAdmissionTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI(); app.include_router(router); self.client = TestClient(app)

    def test_route_requires_version_key_and_preserves_snapshot_response(self):
        path = '/v1/workbench/sessions/s1/structure-repair'
        with patch('services.api.routes.workbench_structure_repair_routes.request_repair') as admit, \
                patch('services.api.routes.workbench_structure_repair_routes._snapshot', return_value={'version': 4}):
            self.assertEqual(self.client.post(path).status_code, 422)
            admit.assert_not_called()
            response = self.client.post(path, headers={'If-Match': '"3"', 'Idempotency-Key': 'repair1'})
            self.assertEqual(response.json(), {'version': 4})
            admit.assert_called_once_with('s1', 3, 'repair1')

    def test_remote_role_cannot_admit_a_call(self):
        client = TestClient(self.client.app, client=('192.0.2.1', 123))
        with patch('services.api.routes.workbench_structure_repair_routes.request_repair') as admit:
            self.assertEqual(client.post('/v1/workbench/sessions/s1/structure-repair',
                headers={'If-Match': '3', 'Idempotency-Key': 'repair1'}).status_code, 403)
            admit.assert_not_called()

    def test_same_key_replay_returns_existing_job_without_get_or_new_admission(self):
        import hashlib, json
        prior = {'job_id': 'already-admitted', 'request_hash':
            hashlib.sha256(json.dumps(['s1', 3, 'structure-repair']).encode()).hexdigest()}
        jobs = Mock(); jobs.find_request_key.return_value = prior
        with patch('services.workbench.structure_repair.ParseJobRepository', return_value=jobs), \
                patch('services.workbench.structure_repair.WorkbenchRepository') as sessions:
            self.assertIs(request_repair('s1', 3, 'same-key'), prior)
            sessions.assert_not_called()
        prior['request_hash'] = 'different'
        with patch('services.workbench.structure_repair.ParseJobRepository', return_value=jobs):
            with self.assertRaises(ValueError): request_repair('s1', 3, 'same-key')

    def test_get_failure_and_unknown_state_never_admit(self):
        parent = {'job_id': 'parent', 'status': 'FAILED', 'output_mode': 'structure_only',
            'hermes_native_status': 'completed', 'hermes_run_id': 'run_parent',
            'workbench_session_id': 's1', 'template_id': 't1', 'source_revision': 'rev1'}
        jobs = Mock(); jobs.find_request_key.return_value = None; jobs.get.return_value = parent
        session = {'version': 3, 'state': {'task': {'id': 'parent'}}}
        templates = Mock(); templates.get_source_revision.return_value = 'rev1'
        templates.get_source_bundle.return_value = {'complete': True}
        agent = Mock(); response = agent.adapter._template_parser_transport._request.return_value
        response.status_code = 503
        with patch('services.workbench.structure_repair.ParseJobRepository', return_value=jobs), \
                patch('services.workbench.structure_repair.WorkbenchRepository', return_value=Mock(get=Mock(return_value=session))), \
                patch('services.workbench.structure_repair.TemplateDocumentRepository', return_value=templates), \
                patch('services.workbench.structure_repair_admission.admit_repair') as admit:
            with self.assertRaises(ValueError): request_repair('s1', 3, 'k', runtime=agent)
            response.json.assert_not_called(); admit.assert_not_called()
            response.status_code = 200
            response.json.return_value = {'run_id': 'run_parent', 'status': 'running', 'completed': False}
            with self.assertRaises(ValueError): request_repair('s1', 3, 'k', runtime=agent)
            admit.assert_not_called()
