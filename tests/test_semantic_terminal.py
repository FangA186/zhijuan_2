"""No-cost-claim business terminal evidence is limited to one explicit semantic failure."""
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services.workbench.semantic_terminal import (CODE, NATIVE_ERROR, closeout_snapshot,
                                                  terminal_evidence)
from services.workbench.structure_feedback import project_template_task


class SemanticTerminalTests(unittest.TestCase):
    def setUp(self):
        self.job = {'job_id': 'job', 'job_kind': 'template_parse', 'semantic_rebind': True,
                    'output_mode': 'structure_only', 'status': 'RECONCILING', 'max_calls': 1,
                    'planned_calls': 1, 'hermes_run_id': 'run_12345678', 'run_ids': ['run_12345678'],
                    'version': 15, 'workbench_session_version': 5, 'source_revision': 2,
                    'semantic_frozen': {'digest': 'frozen'}, 'usage': {}, 'usage_status': 'unknown',
                    'error': 'original', 'error_code': 'HERMES_UPSTREAM_RESULT_UNKNOWN'}
        self.native = {'run_id': 'run_12345678', 'status': 'failed', 'completed': False,
                       'partial': False, 'interrupted': False, 'error': NATIVE_ERROR, 'model': 'model'}
        self.calls = []
        def get(run_ref, timeout=None):
            self.calls.append(run_ref)
            return self.native
        request = SimpleNamespace(role='template_semantic_rebind', max_iterations=1,
                                  model_id='model', task_ref='workbench-structure-job')
        self.agent = SimpleNamespace(_request=lambda *_: request,
            adapter=SimpleNamespace(get_terminal=get))
        self.state = {'task': {'id': 'job', 'status': 'QUEUED'}, 'native_template': {}, 'structure': {}}

    def evidence(self, force=True):
        return terminal_evidence(self.job, self.agent, {}, force=force)

    def test_explicit_terminal_proof_preserves_unknown_cost_and_original_error(self):
        evidence = self.evidence()
        with patch('services.workbench.native_template_workflow.freeze_native', return_value={'digest': 'frozen'}):
            candidate = closeout_snapshot(self.job, 5, self.state, 2, {}, evidence)
        self.assertEqual(candidate['status'], 'FAILED')
        self.assertEqual(candidate['business_terminal_code'], CODE)
        self.assertEqual(candidate['cost_reconciliation'], 'pending_unknown')
        for key in ('usage', 'usage_status', 'error', 'error_code', 'run_ids', 'hermes_run_id'):
            self.assertEqual(candidate[key], self.job[key])
        self.assertEqual(self.calls, ['run_12345678'])
        self.assertEqual(self.job['status'], 'RECONCILING')
        self.assertEqual(candidate['version'], 16)

    def test_missing_or_changed_native_authority_is_not_terminal(self):
        for changes in ({'run_id': 'other'}, {'model': None}, {'partial': True}, {'completed': True},
                        {'interrupted': True}, {'usage': {}}, {'usage': {'total_tokens': 0}},
                        {'error': 'HTTP 503: upstream unavailable'}, {'status': 'running'},
                        {'output': 'untrusted output'}):
            with self.subTest(changes=changes):
                original = self.native
                self.native = {**original, **changes}
                # Empty usage is not an absent native usage report.
                expected = None
                if changes == {'usage': {}}:
                    expected = self.evidence()
                    self.assertIsNone(expected)
                else:
                    self.assertIsNone(self.evidence())
                self.native = original

    def test_auto_poll_other_job_or_multiple_calls_do_not_read_native(self):
        self.assertIsNone(self.evidence(False))
        for changes in ({'semantic_rebind': False}, {'max_calls': 2}, {'planned_calls': 2},
                        {'status': 'RUNNING'}, {'run_ids': ['run_12345678', 'run_other']},
                        {'usage_runs': [{'total_tokens': 1}]}, {'semantic_proposal': {'x': 1}},
                        {'semantic_rejected_proposal': {'x': 1}}, {'output_structure': {'x': 1}},
                        {'feedback': {'received_chars': 1}}, {'usage_status': 'reported'}):
            original = self.job
            self.job = {**original, **changes}
            self.assertIsNone(self.evidence())
            self.job = original
        self.assertEqual(self.calls, [])

    def test_changed_session_source_or_frozen_context_does_not_close(self):
        evidence = self.evidence()
        with patch('services.workbench.native_template_workflow.freeze_native', return_value={'digest': 'frozen'}):
            self.assertIsNone(closeout_snapshot(self.job, 6, self.state, 2, {}, evidence))
            self.assertIsNone(closeout_snapshot(self.job, 5, self.state, 3, {}, evidence))
            self.assertIsNone(closeout_snapshot(self.job, 5, {**self.state, 'task': {'id': 'new'}}, 2, {}, evidence))
        with patch('services.workbench.native_template_workflow.freeze_native', return_value={'digest': 'changed'}):
            self.assertIsNone(closeout_snapshot(self.job, 5, self.state, 2, {}, evidence))

    def test_public_projection_uses_job_status_without_mutating_session(self):
        before = copy.deepcopy(self.state)
        projected = project_template_task(self.job, 'job')
        self.assertEqual(projected['status'], 'RECONCILING')
        self.assertEqual(projected['version'], 15)
        self.assertEqual(self.state, before)
        self.assertNotIn('usage', projected)
        self.assertIsNone(project_template_task(self.job, 'other'))


if __name__ == '__main__':
    unittest.main()
