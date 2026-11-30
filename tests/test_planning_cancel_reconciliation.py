"""Known empty native cancellation is distinct from un-attributed upstream costs."""
import copy
import unittest
from unittest.mock import Mock, patch
from services.worker.planning_reconciliation import reconcile_planning_cancelled


class PlanningCancelReconciliationTests(unittest.TestCase):
    def fixture(self):
        job = {'job_id': 'j', 'job_kind': 'planning', 'status': 'RECONCILING', 'version': 3,
               'run_id': 'run_original', 'usage': {}, 'spec_revision': 2, 'spec_snapshot': {'x': 1},
               'base_plan_hash': 'original', 'error': 'HERMES_DEADLINE_RECONCILE'}
        repo = Mock()
        repo.get_by_job_id.return_value = copy.deepcopy(job)
        repo.replace.side_effect = lambda value, version: value
        native = {'run_id': 'run_original', 'status': 'cancelled', 'completed': False, 'partial': False}
        adapter = Mock()
        adapter.get_terminal.return_value = native
        state = Mock()
        state.get_spec_revision.return_value = 2
        state.get_canonical_spec.return_value = {'x': 1}
        state.get_blueprint.return_value = {'plan_hash': 'original'}
        return job, repo, native, adapter, state

    def test_confirmed_cancel_preserves_original_run_usage_and_error_without_retry(self):
        job, repo, _, adapter, state = self.fixture()
        with patch('services.worker.planning_reconciliation.store', state):
            result = reconcile_planning_cancelled('j', repository=repo, adapter=adapter)
        self.assertEqual(result['status'], 'CANCELLED')
        self.assertEqual(result['cost_reconciliation'], 'unattributed')
        self.assertEqual(result['usage'], {})
        self.assertEqual(result['run_id'], job['run_id'])
        self.assertEqual(result['reconciled_from_error'], job['error'])
        adapter.get_terminal.assert_called_once_with('run_original')
        adapter.run_stage.assert_not_called()
        repo.commit_plan.assert_not_called()
        self.assertEqual(repo.replace.call_args.args[1], 3)

    def test_other_native_states_and_nonempty_output_never_close(self):
        for changes in ({'status': 'failed'}, {'status': 'running'}, {'status': 'unknown'},
                        {'run_id': 'run_other'}, {'completed': True}, {'partial': True},
                        {'output': '{}'}, {'partial': None}):
            job, repo, native, adapter, state = self.fixture()
            native.update(changes)
            with self.subTest(changes=changes), patch('services.worker.planning_reconciliation.store', state):
                with self.assertRaises(ValueError):
                    reconcile_planning_cancelled('j', repository=repo, adapter=adapter)
            repo.replace.assert_not_called()

    def test_changed_spec_or_plan_never_closes(self):
        for method, value in (('get_spec_revision', 3), ('get_canonical_spec', {'x': 2}),
                              ('get_blueprint', {'plan_hash': 'new'})):
            job, repo, _, adapter, state = self.fixture()
            getattr(state, method).return_value = value
            with self.subTest(method=method), patch('services.worker.planning_reconciliation.store', state):
                with self.assertRaises(ValueError):
                    reconcile_planning_cancelled('j', repository=repo, adapter=adapter)
            repo.replace.assert_not_called()


if __name__ == '__main__':
    unittest.main()
