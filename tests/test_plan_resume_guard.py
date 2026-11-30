"""Plan reuse rejects stale or unknown records and has no ordinary-layout fallback."""
import copy
import unittest
from unittest.mock import patch
from services.workbench.plan_resume_guard import validate_plan, freeze_layout
from tests.plan_resume_fixtures import fixture


class PlanResumeGuardTests(unittest.TestCase):
    def test_completed_confirmed_hash_and_current_spec_are_required(self):
        session, draft, planning, _, _ = fixture()
        spec, plan = validate_plan(session, draft, planning, 'planning-job', draft['blueprint']['plan_hash'])
        self.assertEqual(spec, draft['spec'])
        self.assertEqual(plan, draft['blueprint'])
        for field, value in [('status', 'RECONCILING'), ('status', 'RUNNING'),
                ('job_id', 'other'), ('spec_revision', 2), ('generation_mode', 'full')]:
            changed = {**planning, field: value}
            with self.assertRaises(ValueError):
                validate_plan(session, draft, changed, 'planning-job', plan['plan_hash'])

    def test_result_slot_mutation_template_confirmation_or_spec_change_rejected(self):
        session, draft, planning, _, _ = fixture()
        for change in ('result', 'spec', 'confirmation', 'confirmed'):
            d, p = copy.deepcopy(draft), copy.deepcopy(planning)
            if change == 'result': p['result']['slots'].append({'slot_id': 'extra'})
            if change == 'spec': d['spec']['generation_mode'] = 'full'
            if change == 'confirmation': d['template_selection']['confirmation_id'] = 'changed'
            if change == 'confirmed': d['blueprint']['confirmed'] = False
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_plan(session, d, p, 'planning-job', draft['blueprint']['plan_hash'])

    def test_reference_and_native_require_existing_trusted_paths(self):
        session, _, _, source, _ = fixture()
        for mode in ('standard', 'reference', 'native'):
            with self.assertRaises(ValueError):
                freeze_layout(session, source[1], mode)
        session['state']['native_template'] = {'candidate': True}
        with patch('services.workbench.native_template_workflow.freeze_native', return_value={'mode': 'native'}) as freeze:
            self.assertEqual(freeze_layout(session, source[1], 'native'), {'mode': 'native', 'fidelity_policy': 'major_layout_v1'})
            freeze.assert_called_once()
