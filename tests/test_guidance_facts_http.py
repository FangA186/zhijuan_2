"""HTTP submission boundary with isolated repository and non-billing dispatcher."""
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from services.api.main import app
from tests.guidance_explicit_fixture import VALUES
from tests.test_workbench_dynamic_structure_kind import structure


class GuidanceFactsHttpTests(unittest.TestCase):
    def setUp(self):
        self.spec_patch = patch("services.workbench.guidance_submission.SpecService.get_spec", return_value={})
        self.spec_mock = self.spec_patch.start()
        self.addCleanup(self.spec_patch.stop)

    def test_correct_teacher_values_and_missing_input(self):
        with patch('services.workbench.guidance_submission.WorkbenchRepository') as repo, patch('services.workbench.guidance_submission.GenerationWorkflowService.advance') as advance, patch('services.workbench.guidance_submission._resolve_material', return_value=('primary', '统编版《语文》')), patch('services.curriculum.scope_expander.resolve_curriculum_topics', return_value=['第一单元']):
            repo.return_value.get.return_value = {'exam_id': 'isolated', 'version': 1, 'structure': structure(('single_choice',)), 'state': {'workflow': {'draft': VALUES}}}
            client = TestClient(app)
            base = {'target_version': 1, 'confirm_and_continue': True}
            # Return snapshot is mocked; the HTTP body still passes real route validation and service parsing.
            with patch('services.api.routes.workbench_guidance_routes._snapshot', return_value={'session_id': 'test', 'version': 2}):
                response = client.post('/v1/workbench/sessions/test/guidance', headers={'Idempotency-Key': 'facts-http'}, json={**base, 'values': {'grade_label': ''}})
                self.assertEqual(response.status_code, 422)
                advance.assert_not_called()
                response = client.post('/v1/workbench/sessions/test/guidance', headers={'Idempotency-Key': 'facts-http-valid'}, json={**base, 'values': VALUES})
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(advance.call_args.args[3]['changes']['grade_label'], '三年级')
                self.assertEqual(advance.call_args.args[3]['changes']['stage'], 'primary')
