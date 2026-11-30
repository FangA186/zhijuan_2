"""Explicit replacement preserves uncertainty, completed slots and frozen inputs."""
import copy
import json
import unittest
from unittest.mock import Mock
from services.api.settings import settings
from services.workbench.generation_replacement import replacement_slots, replacement_snapshot, terminal_proofs
from services.api.job_attempts import generation_ref
from tools.live_budget_proxy import BudgetProxy
from tools.live_budget_responses import configured_model


def fixture():
    slots = [{'slot_id': 's1', 'status': 'REVIEW_REQUIRED'},
        {'slot_id': 's2', 'status': 'FAIL', 'failure': {'phase': 'author', 'code': 'HERMES_FAILED'}},
        {'slot_id': 's3', 'status': 'AUTHORING', 'failure': {'phase': 'author', 'code': 'HERMES_PROVIDER_RECONCILE'}},
        {'slot_id': 's4', 'status': 'PENDING'}]
    return {'job_id': 'j', 'version': 9, 'status': 'RECONCILING', 'generation_mode': 'student_only',
        'reference_layout_snapshot': {'mode': 'native'}, 'spec_snapshot': {'frozen': True},
        'plan_snapshot': {'plan_hash': 'unchanged'}, 'slots': slots,
        'run_refs': {s['slot_id']: {'author': {'run_id': 'run_abcdefgh' + s['slot_id'],
            'task_ref': 'j:' + s['slot_id'] + ':author', 'state': 'activity'}} for s in slots[1:3]}}


class ReplacementTests(unittest.TestCase):
    def test_preserves_unknown_runs_good_slot_plan_and_original(self):
        job = fixture(); old = copy.deepcopy(job)
        updated = replacement_snapshot(job, [{'provider_result': 'UNKNOWN'}], 'k', 'h', 7)
        self.assertEqual(job, old)
        for key in ('run_refs', 'spec_snapshot', 'plan_snapshot', 'reference_layout_snapshot'):
            self.assertEqual(updated[key], job[key])
        self.assertEqual(updated['slots'][0], job['slots'][0])
        self.assertEqual(updated['completed_slots'], 1)
        self.assertEqual(updated['status'], 'QUEUED')
        self.assertEqual(generation_ref('j', updated['slots'][2]), 'j:s3:resume:1')
        audit = updated['abandoned_generation_attempts'][0]
        self.assertTrue(audit['abandon_unknown_result']); self.assertFalse(audit['cost_known'])
        self.assertEqual(audit['prior_slot_states'][1]['failure']['code'], 'HERMES_PROVIDER_RECONCILE')

    def test_active_non_native_or_full_mode_rejected(self):
        for patch in ({'status': 'RUNNING'}, {'generation_mode': 'full'}, {'reference_layout_snapshot': {'mode': 'reference'}}):
            with self.subTest(patch=patch), self.assertRaises(ValueError): replacement_slots({**fixture(), **patch})

    def test_proofs_get_only_terminal_failed_and_no_output(self):
        job = fixture(); transport = Mock()
        def get(method, path, **_):
            self.assertEqual(method, 'GET')
            r = Mock(status_code=200)
            r.json.return_value = {'run_id': path.rsplit('/', 1)[1], 'model': settings.deepseek_model_id,
                'status': 'failed', 'completed': False, 'partial': False, 'interrupted': False}
            return r
        transport._request.side_effect = get
        proofs = terminal_proofs(job, replacement_slots(job), transport)
        self.assertEqual(len(proofs), 2); self.assertEqual(transport._request.call_count, 2)
        self.assertTrue(all(p['provider_result'] == 'UNKNOWN' for p in proofs))
        for bad in ({'status': 'running'}, {'partial': True}, {'completed': True}, {'model': 'wrong'}):
            r = get('GET', '/v1/runs/run_abcdefghs2'); r.json.return_value.update(bad)
            transport._request.side_effect = None; transport._request.return_value = r
            with self.subTest(bad=bad), self.assertRaises(ValueError): terminal_proofs(job, replacement_slots(job), transport)

    def test_pending_with_old_run_or_non_author_rejected(self):
        job = fixture(); job['run_refs']['s4'] = {'author': {'run_id': 'run_hidden'}}
        with self.assertRaises(ValueError): terminal_proofs(job, [job['slots'][3]], Mock())
        job = fixture(); job['slots'][2]['failure']['phase'] = 'solver'
        with self.assertRaises(ValueError): replacement_slots(job)

    def test_drawing_feedback_names_the_required_shape_without_echoing_input(self):
        from services.exam.student_generation_diagnostics import public_generation_error
        self.assertIn('TWO_PAIRS_OF_X_Y', public_generation_error(ValueError('Invalid scientific points')))
        self.assertEqual(public_generation_error(ValueError('secret source or provider text')), 'STUDENT_STRUCTURE_INVALID')

    def test_explicit_deadline_replacement_can_keep_a_cancelled_interrupted_run_unknown(self):
        job = fixture(); job['slots'][2]['failure']['code'] = 'HERMES_DEADLINE_RECONCILE'
        transport = Mock(); response = Mock(status_code=200)
        response.json.return_value = {'run_id': 'run_abcdefghs3', 'model': settings.deepseek_model_id,
            'status': 'cancelled', 'completed': False, 'partial': False, 'interrupted': True}
        transport._request.return_value = response
        proof = terminal_proofs(job, [replacement_slots(job)[1]], transport)
        self.assertEqual(proof[0]['provider_result'], 'UNKNOWN')
        self.assertEqual(proof[0]['hermes_status'], 'cancelled')

    def test_pending_new_attempt_does_not_erase_or_repeat_historical_runs(self):
        job=fixture();slot=job['slots'][3];slot['resume_attempt']=2
        job['run_refs'][slot['slot_id']]={'author:resume:1':{'run_id':'run_old','state':'activity'}}
        transport=Mock();self.assertEqual(terminal_proofs(job,[slot],transport),[])
        transport._request.assert_not_called()
        self.assertEqual(job['run_refs'][slot['slot_id']]['author:resume:1']['run_id'],'run_old')

    def test_student_output_cap_is_bounded_and_role_specific(self):
        proxy = BudgetProxy(None, 'token', 'upstream')
        for role, cap in [('student_author', 65536), ('planner', 65536), ('author', 4096), ('template_parser', 65536)]:
            instructions = f'Role: {role}.\n' + ('Run-Ref: parser_test\n' if role in {'template_parser','student_author','planner'} else '')
            raw = json.dumps({'model': configured_model(), 'instructions': instructions, 'input': 'test',
                'max_output_tokens': 99999999}).encode()
            # No Run-Ref for ordinary authors; this only exercises pure request preparation.
            if role in {'template_parser','student_author','planner'}:
                from unittest.mock import patch
                with patch('tools.live_budget_proxy.transition'):
                    status, prepared = proxy.prepare('/responses', 'Bearer token', raw)
            else: status, prepared = proxy.prepare('/responses', 'Bearer token', raw)
            self.assertEqual(status, 200); self.assertEqual(json.loads(prepared)['max_output_tokens'], cap)


if __name__ == '__main__': unittest.main()
