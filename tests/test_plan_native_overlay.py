"""Job-only native overlays cannot rewrite, replan or relax a frozen blueprint."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from services.api.store_state import ExamStoreState
from services.workbench.plan_native_overlay import make_native_overlay, validate_native_overlay
from services.workbench.plan_resume_guard import digest
from services.workbench.native_effective_slot import project_frozen_slot
import tests.test_native_group_projection as projection_fixture


def fixture():
    _,_,native=projection_fixture.NativeGroupProjectionTests().fixture()
    base={'structure':{'sections':[]},'confirmed_template':{'template_id':'t'},'template_policy':{'copy_source_content':False}}
    spec={'generation_mode':'student_only'}
    slot={'slot_id':'slot','kind':'material_group','material_group_id':'mg','answer_space_lines':8,'child_slots':[]}
    plan={'exam_id':'exam','spec_revision':4,'plan_revision':1,'canonical_spec':deepcopy(spec),
          'slots':[deepcopy(slot)],'template_snapshot':deepcopy(base)}
    plan['plan_hash']=ExamStoreState._plan_hash(plan)
    layout={'mode':'native','source_sha256':'source','manifest_digest':'manifest'}
    overlay={'schema_version':1,'base_template_hash':digest(base),'plan_hash':plan['plan_hash'],'layout_hash':digest(layout)}
    session={'session_id':'session','exam_id':'exam','state':{'native_template':native}}
    job={'generation_mode':'student_only','spec_snapshot':spec,'plan_snapshot':plan,
         'reference_layout_snapshot':layout,'native_layout_overlay':overlay,'workbench_session_id':'session',
         'plan_resume_authorization':{'authorize_generation':True,'layout_sha256':digest(layout),
            'layout_mode':'native','session_version':9,'plan_job_id':'planning',
            'request_hash':digest(['session',9,'planning',plan['plan_hash'],'native',True])}}
    return session,job,slot,native


class PlanNativeOverlayTests(unittest.TestCase):
    def test_overlay_only_after_exact_undecorated_template_and_preserves_frozen_inputs(self):
        session,job,slot,native=fixture()
        before=deepcopy((session,job,slot))
        with patch('services.exam.template_generation.generation_template',return_value=job['plan_snapshot']['template_snapshot']) as base, \
             patch('services.workbench.plan_resume_guard.freeze_layout',return_value=job['reference_layout_snapshot']):
            overlay=make_native_overlay(session,job['spec_snapshot'],job['plan_snapshot'],{})
        self.assertEqual(overlay,job['native_layout_overlay'])
        self.assertEqual(base.call_args.kwargs,{'exam_id':'exam','include_native':False})
        self.assertEqual((session,job,slot),before)

    def test_changed_base_or_already_bound_plan_not_general_template_bypass(self):
        session,job,slot,native=fixture()
        with patch('services.exam.template_generation.generation_template',return_value={'different':'source'}):
            with self.assertRaisesRegex(ValueError,'BASE_TEMPLATE_CHANGED'):
                make_native_overlay(session,job['spec_snapshot'],job['plan_snapshot'],{})
        for bound in ({'native_content_requirements':[]},{'child_slots':[{'native_content_requirements':[]}]}):
            plan=deepcopy(job['plan_snapshot']);plan['slots'][0].update(bound)
            with patch('services.exam.template_generation.generation_template',return_value=plan['template_snapshot']):
                with self.assertRaisesRegex(ValueError,'ALREADY_BOUND_PLAN'):
                    make_native_overlay(session,job['spec_snapshot'],plan,{})

    def test_real_manifest_projection_adds_only_source_requirements_and_answerlines(self):
        session,job,slot,native=fixture();before=deepcopy((job,slot,native))
        self.assertTrue(validate_native_overlay(job,{**slot,'status':'PENDING'}))
        effective=project_frozen_slot(slot,native,allow_unbound=validate_native_overlay(job,slot))
        self.assertEqual(len(effective['native_content_requirements']),5)
        self.assertEqual([x['component_path'] for x in effective['native_content_requirements']],
                         [f'prompt/{i}' for i in range(5)])
        self.assertEqual(effective['answer_space_lines'],0)
        for key,value in slot.items():
            if key!='answer_space_lines':self.assertEqual(effective[key],value)
        self.assertEqual((job,slot,native),before)
        with self.assertRaisesRegex(ValueError,'REQUIREMENTS_CHANGED'):project_frozen_slot(slot,native)
        legacy=deepcopy(job);legacy.pop('native_layout_overlay')
        self.assertFalse(validate_native_overlay(legacy,slot))

    def test_overlay_rejects_missing_authority_wrong_mode_layout_base_and_changed_slot(self):
        _,job,slot,_=fixture()
        for mutate in [lambda j:j['plan_resume_authorization'].update(authorize_generation=False),
                lambda j:j.update(generation_mode='full'),
                lambda j:j['spec_snapshot'].update(generation_mode='full'),
                lambda j:j['reference_layout_snapshot'].update(mode='reference'),
                lambda j:j['reference_layout_snapshot'].update(source_sha256='changed'),
                lambda j:j['plan_snapshot']['template_snapshot'].update(private_source='unexpected'),
                lambda j:j['native_layout_overlay'].update(extra='notallowed')]:
            bad=deepcopy(job);mutate(bad)
            with self.assertRaises(ValueError):validate_native_overlay(bad,slot)
        for bad in ({**slot,'slot_id':'missing'},{**slot,'answer_space_lines':999},{**slot,'kind':'short_answer'}):
            with self.assertRaisesRegex(ValueError,'PLAN_SLOT_CHANGED'):validate_native_overlay(job,bad)

    def test_original_plan_digest_is_recomputed_even_when_stale_hash_strings_match(self):
        _,job,slot,_=fixture()
        changed=deepcopy(job)
        changed['plan_snapshot']['slots'][0]['answer_space_lines']=99
        matching=deepcopy(changed['plan_snapshot']['slots'][0])
        with self.assertRaises(ValueError):validate_native_overlay(changed,matching)

    def test_overlay_cannot_disagree_with_the_explicit_authorized_layout_hash(self):
        _,job,slot,_=fixture()
        job['plan_resume_authorization']['layout_sha256']='otherauthorizedlayout'
        with self.assertRaises(ValueError):validate_native_overlay(job,slot)

    def test_canonical_spec_request_hash_and_layout_mode_are_frozen_authority(self):
        _,job,slot,_=fixture()
        for change in [lambda j:j['plan_snapshot']['canonical_spec'].update(extra='unapproved'),
                       lambda j:j['plan_resume_authorization'].update(request_hash='fake'),
                       lambda j:j['plan_resume_authorization'].update(layout_mode='reference')]:
            bad=deepcopy(job);change(bad)
            with self.assertRaises(ValueError):validate_native_overlay(bad,{**slot,'status':'PENDING'})
