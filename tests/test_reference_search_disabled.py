"""Current production policy, deliberately without any policy override."""
import copy
import unittest
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.api.routes.template_search_routes import router
from services.template_search import worker, search_tool, read_tool, hermes_runtime
from services.template_search.job_service import TemplateSearchJobService
from services.template_search.job_tool_calls import SearchToolCalls
from services.template_search.policy import SearchDisabled


class ReferenceSearchDisabledTests(unittest.TestCase):
    def test_old_client_cannot_create_or_replay_a_search_job(self):
        app = FastAPI()
        app.include_router(router)
        from tests.test_template_search_routes import upload_payload
        request = {key: value for key, value in upload_payload().items() if key != 'files'}
        with patch('services.api.routes.template_search_routes.TemplateSearchJobService') as factory:
            response = TestClient(app).post('/v1/exams/template-search/jobs', json=request,
                                             headers={'Idempotency-Key': 'old-client-request'})
        self.assertEqual(response.status_code, 410)
        self.assertEqual(response.json()['detail']['code'], 'REFERENCE_SEARCH_DISABLED')
        factory.assert_not_called()
        jobs = Mock()
        service = TemplateSearchJobService(jobs=jobs, templates=Mock(), runtime=Mock())
        with self.assertRaises(SearchDisabled):
            service.start('old-client-request', request)
        jobs.find_by_request_key.assert_not_called()
        jobs.admit.assert_not_called()

    def test_tools_and_runtime_reject_before_external_calls_or_reservations(self):
        jobs = Mock()
        with patch.object(search_tool, 'search') as search, patch.object(read_tool, 'fetch_url') as fetch:
            with self.assertRaises(SearchDisabled):
                search_tool.search_bound_job(jobs, 'job', 'paper')
            with self.assertRaises(SearchDisabled):
                read_tool.read_bound_url(jobs, Mock(), 'job', 'https://example.org/paper.pdf')
        jobs.reserve.assert_not_called()
        search.assert_not_called()
        fetch.assert_not_called()
        with patch.object(hermes_runtime.container_runtime, 'start') as start:
            with self.assertRaises(SearchDisabled):
                hermes_runtime.HermesTemplateSearchRuntime().run({}, Mock(), lambda: False)
        start.assert_not_called()
        calls = SearchToolCalls()
        with self.assertRaises(SearchDisabled):
            calls.reserve('job', 'call', 'search', 'provider')
        self.assertFalse(calls.tool_dispatch_allowed('job', 'call'))

    def test_queued_jobs_cancel_before_claim_and_unknown_receipts_remain_unknown(self):
        for external in (False, True):
            jobs = Mock()
            original = {'job_id': 'job', 'status': 'QUEUED', 'version': 3,
                        'usage_status': 'unknown', 'usage': {'hermes': {'total_tokens': 7}}}
            if external:
                original['hermes_run_id'] = 'run_existing'
            jobs.get.return_value = copy.deepcopy(original)
            jobs.calls.return_value = []
            with patch.object(worker, 'TemplateSearchJobRepository', return_value=jobs), \
                 patch.object(worker, 'HermesTemplateSearchRuntime') as runtime:
                worker.run_search_job('job', repository=Mock())
            runtime.assert_not_called()
            jobs.claim.assert_not_called()
            if external:
                jobs.cancel.assert_not_called()
                saved = jobs.replace.call_args.args[0]
                self.assertEqual(saved['status'], 'RECONCILING')
                self.assertEqual(saved['usage'], original['usage'])
                self.assertEqual(saved['usage_status'], 'unknown')
            else:
                jobs.cancel.assert_called_once_with('job')
