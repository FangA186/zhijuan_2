import unittest
from unittest.mock import patch, Mock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.workbench.execution_runtime import execution_runtime, require_background, runtime_guidance
from services.api.routes import workbench_routes, workbench_control_routes, workbench_guidance_routes


class ExecutionRuntimeTests(unittest.TestCase):
    def setUp(self):
        from services.workbench.execution_runtime import _cache
        _cache.clear()

    def test_missing_worker_or_dispatcher_is_not_ready_and_cache_cannot_keep_old_green(self):
        with patch('services.workbench.execution_runtime._probe_heartbeats', return_value={'worker': {'ok': True}, 'dispatcher': {'ok': True}}):
            self.assertTrue(execution_runtime(fresh=True)['ready'])
        with patch('services.workbench.execution_runtime._probe_heartbeats', return_value={'worker': {'ok': False}, 'dispatcher': {'ok': True}}):
            result = execution_runtime(fresh=True)
        self.assertFalse(result['ready']); self.assertEqual(result['reason_codes'], ['WORKER_UNAVAILABLE'])
        self.assertNotIn('metadata', result)

    def test_unknown_probe_fails_closed(self):
        with patch('services.workbench.execution_runtime._probe_heartbeats', side_effect=TimeoutError):
            self.assertFalse(execution_runtime(fresh=True)['ready'])

    def test_failure_and_cancellation_are_not_relabelled_as_queued_or_running(self):
        bad = {'ready': False}
        for status in ['FAILED', 'CANCELLED', 'COMPLETED']:
            self.assertEqual(runtime_guidance({'status': status}, {'status_label': '原终态'}, bad)['status_label'], '原终态')
        self.assertIn('未开始', runtime_guidance({'status': 'QUEUED'}, {}, bad)['status_label'])
        self.assertIn('待核对', runtime_guidance({'status': 'RUNNING'}, {}, bad)['status_label'])

    def test_only_exact_existing_request_may_be_read_again_while_offline(self):
        with patch('services.workbench.execution_runtime.execution_runtime', return_value={'ready': False, 'message': '后台不可用', 'reason_codes': []}), \
             patch('services.workbench.execution_runtime._existing_request', return_value=True):
            require_background('session', 'same-key')

    def test_offline_routes_reject_before_any_new_job_or_upload_and_edits_stay_local(self):
        app = FastAPI()
        for router in [workbench_routes.router, workbench_control_routes.router, workbench_guidance_routes.router]: app.include_router(router)
        client = TestClient(app)
        with patch('services.workbench.execution_runtime._probe_heartbeats', return_value={}), \
             patch('services.workbench.execution_runtime._existing_request', return_value=False), \
             patch.object(workbench_routes, 'upload_structure') as upload, \
             patch.object(workbench_routes, 'WorkbenchRepository') as repo, \
             patch.object(workbench_control_routes, 'apply_revision') as apply:
            response = client.post('/v1/workbench/sessions/s/uploads', json={'target_version': 1,
                'files': [{'filename': 'x.docx', 'content_base64': 'eA=='}]}, headers={'Idempotency-Key': 'new'})
            self.assertEqual(response.status_code, 503); self.assertEqual(response.json()['detail']['code'], 'BACKGROUND_UNAVAILABLE')
            response = client.post('/v1/workbench/sessions/s/messages', json={'target_version': 1,
                'message_id': 'm', 'text': '生成试卷', 'role': 'teacher'}, headers={'Idempotency-Key': 'm'})
            self.assertEqual(response.status_code, 503)
            response = client.post('/v1/workbench/sessions/s/input-revisions/apply', json={'revision_id': 'saved', 'authorize_model': True},
                headers={'If-Match': '1', 'Idempotency-Key': 'new'})
            self.assertEqual(response.status_code, 503)
            upload.assert_not_called(); repo.assert_not_called(); apply.assert_not_called()
        # Saving revisions does not need a live worker; neither does interrupting a queued task.
        with patch.object(workbench_control_routes, 'ControlRepository') as control, \
             patch.object(workbench_control_routes, 'snapshot', return_value={'version': 2}):
            response = client.post('/v1/workbench/sessions/s/input-revisions', json={'message_id': 'm', 'text': '修订', 'files': []},
                headers={'If-Match': '1', 'Idempotency-Key': 'save'})
            self.assertEqual(response.status_code, 200); control.return_value.mutate.assert_called_once()
