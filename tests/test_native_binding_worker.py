"""Bootstrap worker never replays UNKNOWN, duplicate deliveries or changed source."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from reference_code.adapter_contract import RunResult
from services.workbench.native_binding_worker import run_native_binding
from tests.native_binding_fixtures import fixture
from tests.test_workbench_structure_unknown import _Jobs


class NativeBindingWorkerTests(unittest.TestCase):
    def run_case(self, result=None, *, status='QUEUED', prepare_error=False, compile_error=False, run_id=None, conflict=False):
        job, _, source, _ = fixture(status)
        if run_id: job.update(hermes_run_id=run_id, run_ids=[run_id], source_normalization={'validated': True})
        jobs = _Jobs(job)
        if conflict:
            jobs.replace = Mock(side_effect=RuntimeError('CAS conflict'))
        agent = Mock()
        agent.prepare.return_value = {'source_normalization': {'validated': True}}
        if prepare_error: agent.prepare.side_effect = ValueError('local source unsupported')
        def parse(job, bundle, emit, cancelled):
            emit({'event': 'hermes_run_admitted', 'task_ref': 'workbench-structure-binding', 'run_id': 'run_original'})
            return result
        agent.parse.side_effect = parse
        agent.reconcile.return_value = result
        compile = Mock(side_effect=ValueError('shape rejected') if compile_error else None, return_value={'record': True})
        fake = SimpleNamespace(compile_initial_binding=compile)
        with patch('services.workbench.native_binding_worker.ParseJobRepository', return_value=jobs), \
             patch('services.workbench.native_binding_worker.check_native_binding', return_value=source[1]) as check, \
             patch('services.workbench.native_binding_worker.save_native_binding', return_value={'status': 'COMPLETED'}) as save, \
             patch('services.workbench.native_binding_jobs.sync_native_failure'), \
             patch.dict(sys.modules, {'services.workbench.native_binding_compile': fake}):
            output = run_native_binding('binding', repository=jobs, runtime=agent, reconcile=status=='RECONCILING')
        return output, jobs.job, agent, compile, save, check

    def test_success_compiles_frozen_structure_and_persists_private_candidate(self):
        output, job, agent, compile, save, _ = self.run_case(RunResult('SUCCEEDED', {'bindings': []}, (), {}, None))
        self.assertEqual(output['status'], 'COMPLETED')
        self.assertEqual(job['native_candidate'], {'bindings': []})
        self.assertEqual(compile.call_args.args[1], job['native_frozen_structure'])
        self.assertEqual(compile.call_args.kwargs['normalization'], {'validated': True})
        save.assert_called_once(); agent.parse.assert_called_once()

    def test_local_prepare_failure_and_duplicate_claim_are_zero_model(self):
        for options in ({'prepare_error': True}, {'conflict': True}):
            _, job, agent, _, save, _ = self.run_case(**options)
            agent.parse.assert_not_called(); save.assert_not_called()
            self.assertEqual(job['status'], 'QUEUED' if options.get('conflict') else 'FAILED')

    def test_unknown_retains_run_without_compile_or_automatic_retry(self):
        _, job, agent, compile, save, _ = self.run_case(RunResult('UNKNOWN', None, (), {}, 'unknown'))
        self.assertEqual(job['status'], 'RECONCILING')
        self.assertEqual(job['run_ids'], ['run_original'])
        self.assertFalse(job['reconcile_auto_poll'])
        compile.assert_not_called(); save.assert_not_called()
        _, _, agent, _, _, _ = self.run_case(status='RECONCILING')
        agent.parse.assert_not_called(); agent.reconcile.assert_not_called()

    def test_explicit_reconcile_only_gets_old_run_and_rejected_payload_stays_private(self):
        _, job, agent, compile, save, _ = self.run_case(RunResult('SUCCEEDED', {'bindings': []}, (), {}, None),
            status='RECONCILING', run_id='run_original', compile_error=True)
        agent.prepare.assert_not_called(); agent.parse.assert_not_called()
        agent.reconcile.assert_called_once()
        self.assertEqual(agent.reconcile.call_args.args[2], 'run_original')
        self.assertEqual(job['status'], 'FAILED')
        self.assertEqual(job['native_candidate'], {'bindings': []})
        save.assert_not_called()
