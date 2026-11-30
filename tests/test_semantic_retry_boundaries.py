"""Teacher transport, native eligibility and late-result isolation for semantic retries."""
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException
from pydantic import ValidationError
from reference_code.adapter_contract import RunResult
from services.api.routes.workbench_structure_repair_routes import SemanticRetryRequest, semantic_rebind_retry
from services.workbench.semantic_retry_projection import semantic_retry_projection
from services.template_documents.structure_reconciliation import _reconcile_structure
from services.template_documents.reconciliation import _finish_failure, _mutate
from tests.semantic_retry_fixtures import fixtures, FakeJobs


class SemanticRetryBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.old, self.state, self.bundle, self.new, self.native, self.agent = fixtures()
        self.data = {'session_id': 's', 'version': 5, 'state': self.state}

    def projection(self):
        templates = SimpleNamespace(get_source_bundle=lambda _: self.bundle, get_source_revision=lambda _: 2)
        with patch('services.workbench.semantic_retry_projection.TemplateDocumentRepository', return_value=templates), \
             patch('services.workbench.semantic_retry_projection.freeze_native', return_value={'digest': 'frozen'}):
            return semantic_retry_projection(self.data, self.old, runtime=self.agent)

    def test_eligibility_requires_read_only_native_failed_proof_not_local_unknown(self):
        before = copy.deepcopy(self.data)
        self.assertTrue(self.projection()['eligible'])
        self.native['status'] = 'running'
        self.assertFalse(self.projection()['eligible'])
        self.native['status'] = 'failed'; self.native['partial'] = True
        self.assertFalse(self.projection()['eligible'])
        self.native['partial'] = False
        self.agent.adapter.get_terminal.side_effect = TimeoutError
        self.assertFalse(self.projection()['eligible'])
        self.assertEqual(self.data, before)

    def test_transport_requires_strict_explicit_true_version_key_and_forbids_extra_fields(self):
        for value in ('true', 1, None):
            with self.assertRaises(ValidationError):
                SemanticRetryRequest(previous_job_id='old', authorize_new_call=value)
        with self.assertRaises(ValidationError):
            SemanticRetryRequest(previous_job_id='old', authorize_new_call=True, new_model='other')
        for version, key, authorize in ((None, 'k', True), ('0', 'k', True), ('5', None, True), ('5', 'k', False)):
            with self.assertRaises(HTTPException) as caught:
                semantic_rebind_retry('s', SemanticRetryRequest(previous_job_id='old', authorize_new_call=authorize), version, key)
            self.assertEqual(caught.exception.status_code, 422)
        with patch('services.workbench.semantic_retry.request_semantic_retry') as submit, \
             patch('services.api.routes.workbench_structure_repair_routes._snapshot', return_value={'version': 6}):
            result = semantic_rebind_retry('s', SemanticRetryRequest(previous_job_id='old', authorize_new_call=True), '"5"', 'k')
        submit.assert_called_once_with('s', 5, 'k', 'old', True)
        self.assertEqual(result, {'version': 6})

    def test_superseded_early_unknown_failed_success_and_missing_bundle_never_touch_session(self):
        self.old.update(superseded_by='new', stop_requested=True)
        jobs = FakeJobs(self.old, self.state, self.bundle)
        for result in (RunResult('SUCCEEDED', {'x': 1}, (), {}, None),
                       RunResult('FAILED', None, (), {}, 'HERMES_OUTPUT_INVALID'),
                       RunResult('UNKNOWN', None, (), {}, 'HERMES_UPSTREAM_RESULT_UNKNOWN')):
            runtime = SimpleNamespace(require_isolated_profile=lambda: None, reconcile=lambda *_: result)
            with patch('services.template_documents.structure_reconciliation.TemplateDocumentRepository') as templates, \
                 patch('services.workbench.repository.WorkbenchRepository') as workbench:
                templates.return_value.get_source_bundle.return_value = self.bundle
                observed = _reconcile_structure(self.old, jobs, runtime, True)
            self.assertEqual(observed['status'], 'RECONCILING')
            workbench.assert_not_called()
        with patch('services.template_documents.structure_reconciliation.TemplateDocumentRepository') as templates, \
             patch('services.workbench.repository.WorkbenchRepository') as workbench:
            templates.return_value.get_source_bundle.return_value = None
            self.assertEqual(_reconcile_structure(self.old, jobs, runtime, True)['status'], 'RECONCILING')
            workbench.assert_not_called()
        self.assertEqual(jobs.writes, [])

    def test_superseded_cost_only_reconcile_records_trusted_usage_on_old_job(self):
        self.old.update(superseded_by='new', stop_requested=True, cost_reconciliation='pending_unknown')
        jobs = FakeJobs(self.old, self.state, self.bundle)
        usage = {'source': 'budget_proxy', 'task_ref': 'workbench-structure-old',
                 'prompt_tokens': 1, 'completion_tokens': 2, 'total_tokens': 3}
        runtime = SimpleNamespace(require_isolated_profile=lambda: None,
                                  reconcile=lambda *_: RunResult('FAILED', None, (), usage, 'HERMES_OUTPUT_INVALID'))
        with patch('services.template_documents.structure_reconciliation.TemplateDocumentRepository') as templates:
            templates.return_value.get_source_bundle.return_value = self.bundle
            observed = _reconcile_structure(self.old, jobs, runtime, True)
        self.assertEqual(observed['status'], 'RECONCILING')
        self.assertEqual(observed['cost_reconciliation'], 'pending_unknown')
        self.assertEqual(observed['usage_runs'], [usage])
        self.assertEqual(observed['hermes_run_id'], 'run_old123456')

    def test_racing_late_failure_mutation_cannot_replace_superseded_state(self):
        self.old.update(superseded_by='new', stop_requested=True)
        jobs = FakeJobs(self.old, self.state, self.bundle)
        with patch('services.workbench.repository.WorkbenchRepository') as workbench:
            self.assertEqual(_finish_failure(jobs, 'old', 'HERMES_OUTPUT_INVALID'), self.old)
            _mutate(jobs, 'old', status='FAILED', stage='failed')
        workbench.assert_not_called()
        self.assertEqual(jobs.job, self.old)

    def test_inflight_native_result_arriving_after_supersede_cannot_fail_or_save_new_session(self):
        for status in ('SUCCEEDED', 'FAILED', 'UNKNOWN', 'RAISE'):
            jobs = FakeJobs(self.old, self.state, self.bundle)
            def finish(*_):
                jobs.job.update(superseded_by='new', stop_requested=True, version=9)
                if status == 'RAISE':
                    raise RuntimeError('transport interrupted')
                return RunResult(status, {'x': 1} if status == 'SUCCEEDED' else None, (), {}, None)
            runtime = SimpleNamespace(require_isolated_profile=lambda: None, reconcile=finish)
            with patch('services.template_documents.structure_reconciliation.TemplateDocumentRepository') as templates, \
                 patch('services.workbench.repository.WorkbenchRepository') as workbench, \
                 patch('services.workbench.structure_worker._save') as save:
                templates.return_value.get_source_bundle.return_value = self.bundle
                result = _reconcile_structure(self.old, jobs, runtime, True)
            self.assertEqual(result['status'], 'RECONCILING')
            self.assertEqual(result['superseded_by'], 'new')
            self.assertEqual(result['version'], 9)
            workbench.assert_not_called()
            save.assert_not_called()
            self.assertEqual(jobs.writes, [])

    def test_failure_between_initial_check_and_cas_does_not_change_superseded_job(self):
        jobs = FakeJobs(self.old, self.state, self.bundle)
        previous_get = jobs.get
        calls = []
        def get(job_id):
            calls.append(job_id)
            if len(calls) > 1:
                jobs.job.update(superseded_by='new', stop_requested=True, version=9)
            return previous_get(job_id)
        jobs.get = get
        with patch('services.workbench.repository.WorkbenchRepository') as workbench:
            result = _finish_failure(jobs, 'old', 'HERMES_OUTPUT_INVALID')
        workbench.assert_not_called()
        self.assertEqual(result['status'], 'RECONCILING')
        self.assertEqual(result['version'], 9)


if __name__ == '__main__': unittest.main()
