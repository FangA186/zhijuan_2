import copy
import unittest
from unittest.mock import Mock, patch
from reference_code.adapter_contract import RunResult
from services.workbench.structure_binding_stage import prepare_structure_stages, recover_structure_payload
from services.workbench.processing_stages import processing_stages
from tests.test_native_proposal_strict_schema import structure_payload, provider_proposal


class StageRetentionTests(unittest.TestCase):
    def test_completed_generation_uses_persisted_per_slot_run_references(self):
        job = {'status':'COMPLETED','run_refs':{'slot_001':{'author':{'run_id':'run_saved'}}}}
        self.assertEqual(processing_stages({},job)['upstream']['status'],'COMPLETED')
        job['status']='RECONCILING'
        self.assertEqual(processing_stages({},job)['upstream']['status'],'UNKNOWN')
        for refs in [None,[],{'slot_001':None},{'slot_001':{'author':{}}}]:
            self.assertEqual(processing_stages({},dict(status='COMPLETED',run_refs=refs))['upstream']['status'],'NOT_STARTED')

    def test_offline_running_is_unknown_but_a_known_terminal_result_stays_terminal(self):
        state = {'structure': structure_payload(None)}
        job = {'status':'RUNNING','native_bootstrap':True}
        stages = processing_stages(state, job, {'ready':False})
        self.assertEqual(stages['structure']['status'], 'VALIDATED')
        self.assertEqual(stages['upstream']['status'], 'UNKNOWN')
        self.assertEqual(stages['binding']['status'], 'UNKNOWN')
        job.update(status='FAILED', hermes_native_status='completed')
        stages = processing_stages(state, job, {'ready':False})
        self.assertEqual(stages['upstream']['status'], 'COMPLETED')
        self.assertEqual(stages['binding']['status'], 'FAILED')

    def test_layout_block_does_not_erase_confirmed_requirements_or_blueprint(self):
        state = {'structure': structure_payload(None), 'workflow': {'stage':'blocked',
                 'authorization':None, 'plan_id':'saved-plan', 'spec_revision':1,
                 'confirmed_template':{'template_id':'t1','confirmation_id':'confirmed'}}}
        stages = processing_stages(state, {'status':'COMPLETED','job_kind':'planning','run_id':'run_planner'})
        self.assertEqual(stages['confirmation']['status'], 'CONFIRMED')
        self.assertEqual(stages['upstream']['status'], 'COMPLETED')
        self.assertEqual(state['workflow']['plan_id'], 'saved-plan')

    def test_local_preparation_does_not_claim_model_execution(self):
        state = {'structure': structure_payload(None)}
        job = {'status': 'RUNNING', 'native_bootstrap': True, 'stage': 'preprocessing'}
        self.assertEqual(processing_stages(state, job)['upstream']['status'], 'NOT_STARTED')
        job['hermes_run_id'] = 'run_actual'
        self.assertEqual(processing_stages(state, job)['upstream']['status'], 'RUNNING')
        job['status'] = 'COMPLETED'
        self.assertEqual(processing_stages(state, job)['upstream']['status'], 'COMPLETED')

    def test_native_failure_does_not_relabel_the_original_as_structure_failure(self):
        from services.workbench.snapshot import _files
        data = {'session_id': 's', 'state': {'structure': structure_payload(None)},
                'files': [{'id':'f','template_id':'t1','kind':'original','media_type':'application/pdf'}]}
        for status in ('FAILED','RECONCILING','RUNNING','QUEUED'):
            job = {'job_kind':'template_parse','native_bootstrap':True,
                   'workbench_session_id':'s','template_id':'t1','status':status}
            self.assertEqual(_files(data, job)[0]['structure_status'], 'READY')

    def test_invalid_binding_keeps_valid_structure_but_does_not_approve_binding(self):
        payload = structure_payload(provider_proposal())
        original = copy.deepcopy(payload)
        with patch('services.workbench.structure_binding_stage.annotate_structure_capability',
                   side_effect=lambda value, bundle: (value, None)), \
             patch('services.workbench.structure_binding_stage.compile_proposal',
                   side_effect=ValueError('NATIVE_SELECTOR_INVALID')):
            structure, native, capability, binding = prepare_structure_stages({}, {}, payload)
        self.assertEqual(payload, original)
        self.assertEqual(structure['sections'], payload['sections'])
        self.assertIsNone(native)
        self.assertEqual(binding['status'], 'FAILED')

    def test_malformed_structure_is_never_salvaged(self):
        payload = structure_payload({'bindings': []})
        payload['sections'][0]['score_x100'] = 200
        with self.assertRaisesRegex(ValueError, '分值'):
            prepare_structure_stages({}, {}, payload)

    def test_partial_unknown_or_repair_cannot_use_salvage(self):
        payload = structure_payload({'bindings': []})
        result = RunResult('FAILED', payload, (), {}, 'HERMES_OUTPUT_INVALID:shape')
        self.assertIs(recover_structure_payload(result, {'hermes_native_status': 'completed'}, {}), payload)
        self.assertIsNone(recover_structure_payload(result, {}, {}))
        self.assertIsNone(recover_structure_payload(result, {'hermes_native_status': 'completed'}, {'repair_attempt': 1}))
        self.assertIsNone(recover_structure_payload(RunResult('UNKNOWN', payload, (), {}, None),
            {'hermes_native_status': 'completed'}, {}))

    def test_binding_unknown_and_confirmation_are_independent_of_retained_structure(self):
        state = {'structure': structure_payload(None), 'workflow': {}}
        stages = processing_stages(state, {'template_id': 't1', 'native_bootstrap': True,
                                          'status': 'RECONCILING'})
        self.assertEqual(stages['structure']['status'], 'VALIDATED')
        self.assertEqual(stages['binding']['status'], 'UNKNOWN')
        self.assertEqual(stages['confirmation']['status'], 'NEEDS_CONFIRMATION')
        self.assertEqual(stages['upstream']['status'], 'UNKNOWN')
        self.assertEqual(processing_stages(state, {'template_id': 'different'})['structure']['status'], 'PENDING')


if __name__ == '__main__': unittest.main()


def test_unknown_edit_reason_never_requests_an_unavailable_interrupt():
    from services.workbench.control_policy import controls
    value = controls({'state': {}, 'exam_id': 'exam'}, [{'status': 'RECONCILING'}])
    assert not value['can_interrupt'] and not value['can_edit']
    assert '待核对' in value['edit_reason']
    assert '请先中断' not in value['edit_reason']
