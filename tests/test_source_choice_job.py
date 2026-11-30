"""Pure revision builders: new job identity, brief scope and precondition fences."""
import copy
import unittest

from services.api.store_state import ExamStoreState
from services.workbench.source_choice_job import (apply_slot_brief, build_revision_job,
                                                 revision_plan, validate_preconditions)


def job(**changes):
    value = {'job_id': 'old', 'exam_id': 'e', 'workbench_session_id': 's', 'status': 'COMPLETED',
             'version': 556, 'revision': 1, 'spec_revision': 1, 'generation_mode': 'student_only',
             'spec_snapshot': {'confirmed_template': {'template_version': 4}, 'title': '卷'},
             'plan_snapshot': {'plan_hash': 'h1', 'revision': 1},
             'reference_layout_snapshot': {'mode': 'pdf_components', 'structure_version': 2,
                                           'component_digest': 'c1'},
             'tokens_used': 900, 'tokens_used_known': True, 'estimated_cost_cny': 1.5,
             'usage_status': 'PARTIAL_UNKNOWN', 'error': 'old', 'error_code': 'OLD', 'logs': [1],
             'activity': [1], 'activity_seq': 9, 'run_refs': {'slot_001': {'x': 1}},
             'slots': [{'slot_id': 'slot_001', 'status': 'READY'}],
             'failed_generation_retries': [1], 'plan_resume_authorization': {'k': 1}}
    value.update(changes)
    return value


def session(**changes):
    value = {'session_id': 's', 'exam_id': 'e', 'version': 33,
             'state': {'structure': {'version': 2, 'template_id': 't'},
                       'workflow': {'generation_job_id': 'old', 'stage': 'completed'},
                       'task': {'id': 'old', 'status': 'COMPLETED'},
                       'pdf_component_template': {'status': 'DRAFT_ONLY_READY',
                                                  'binding': {'digest': 'c1'}}}}
    value.update(changes)
    return value


def plan():
    return {'plan_id': 'p2', 'revision': 2, 'plan_hash': 'h2',
            'slots': [{'slot_id': 'slot_001', 'kind': 'single_choice', 'status': 'READY'},
                      {'slot_id': 'slot_028', 'kind': 'material_group',
                       'child_slots': [{'slot_id': 'child'}], 'design_brief': 'old', 'objective': 'old'}]}


class RevisionJobTests(unittest.TestCase):
    def build(self, brief=None):
        return build_revision_job(job(), plan(), {'mode': 'pdf_components'}, 's',
                                  {'source_question_ids': ['q1']}, 'key', 33, brief)

    def test_new_job_starts_clean_and_keeps_frozen_spec(self):
        built = self.build()
        self.assertNotEqual(built['job_id'], 'old')
        self.assertEqual(built['revision'], 2)
        self.assertEqual(built['status'], 'QUEUED')
        self.assertEqual(built['version'], 1)
        for key in ('tokens_used', 'estimated_cost_cny', 'error', 'error_code', 'run_refs', 'activity'):
            self.assertIn(key, built)
        self.assertIsNone(built['tokens_used'])
        self.assertIsNone(built['estimated_cost_cny'])
        self.assertIsNone(built['error'])
        self.assertEqual(built['run_refs'], {})
        self.assertEqual([slot['status'] for slot in built['slots']], ['PENDING', 'PENDING'])
        self.assertEqual(built['spec_snapshot'], job()['spec_snapshot'])
        self.assertNotIn('failed_generation_retries', built)
        self.assertNotIn('plan_resume_authorization', built)
        self.assertEqual(built['source_choice_revision']['previous_job_id'], 'old')
        self.assertEqual(built['source_choice_revision']['previous_job_version'], 556)

    def test_brief_is_recorded_with_the_revision(self):
        built = self.build({'slot_id': 'slot_028', 'design_brief': '新说明', 'objective': '新目标'})
        self.assertEqual(built['source_choice_revision']['brief']['design_brief'], '新说明')

    def test_job_input_is_not_mutated(self):
        original = job()
        before = copy.deepcopy(original)
        build_revision_job(original, plan(), {'mode': 'pdf_components'}, 's',
                           {'source_question_ids': ['q1']}, 'key', 33)
        self.assertEqual(original, before)


def structure(kind='single_choice'):
    return {'schema_version': 1, 'template_id': 't', 'version': 3,
            'header': {'title': '卷', 'total_score_x100': 200, 'duration_minutes': 10,
                       'student_fields': [], 'source_region': None},
            'layout': {'paper_size': 'A4', 'columns': 1, 'font_size_pt': 11},
            'sections': [{'id': 'section_1', 'title': '一、选择题', 'score_x100': 200, 'questions': [
                {'id': 'q1', 'number_label': '1', 'kind': kind, 'score_x100': 200,
                 'source_pages': [1], 'answer_space': {'lines': None, 'height_mm': None},
                 'children': []}]}],
            'material_groups': [], 'unresolved': []}


def plan_with_snapshot():
    return {'plan_id': 'p1', 'exam_id': 'e', 'revision': 1, 'plan_revision': 1, 'plan_hash': 'h1',
            'spec_revision': 1, 'canonical_spec': {},
            'template_snapshot': {'source_kind': 'upload', 'purpose': 'practice',
                                  'curriculum': {'textbook_id': 'b'}, 'template_match': {},
                                  'template_policy': {}, 'confirmed_template': {'template_id': 't'},
                                  'structure': {'sections': []}},
            'slots': [{'slot_id': 'slot_001', 'template_slot_id': 'section_1:slot:1',
                       'section_id': 'section_1', 'section_title': '一、选择题', 'section_order': 1,
                       'kind': 'multiple_choice', 'score_x100': 200, 'order': 1,
                       'template_curriculum_match': {'source_match': {}}}]}


class RevisionPlanTests(unittest.TestCase):
    def build(self):
        value = job()
        value['plan_snapshot'] = plan_with_snapshot()
        value['spec_snapshot'] = {'confirmed_template': {'template_id': 't'}}
        return revision_plan(value, structure(), {'section_ids': ['section_1'],
                                                 'source_question_ids': ['q1']})

    def test_keeps_full_upload_snapshot_and_generation_slot_shape(self):
        plan = self.build()
        self.assertEqual(plan['template_snapshot']['source_kind'], 'upload')
        self.assertEqual(plan['template_snapshot']['curriculum'], {'textbook_id': 'b'})
        slot = plan['template_snapshot']['structure']['sections'][0]['slots'][0]
        self.assertEqual(slot['template_slot_id'], 'section_1:slot:1')
        self.assertEqual(slot['kind'], 'single_choice')
        self.assertEqual(plan['slots'][0]['kind'], 'single_choice')
        self.assertEqual(plan['plan_hash'], ExamStoreState._plan_hash(plan))
        self.assertEqual(plan['revision'], 2)

    def test_slim_confirmation_record_is_never_used_as_the_snapshot(self):
        plan = self.build()
        self.assertNotEqual(plan['template_snapshot'], {'template_id': 't'})
        self.assertIn('structure', plan['template_snapshot'])
        self.assertTrue(plan['template_snapshot']['structure']['sections'][0]['slots'])


class BriefTests(unittest.TestCase):
    def test_only_a_material_group_brief_can_change(self):
        value = apply_slot_brief(plan(), {'slot_id': 'slot_028', 'design_brief': '新说明', 'objective': '新目标'})
        target = next(slot for slot in value['slots'] if slot['slot_id'] == 'slot_028')
        self.assertEqual((target['design_brief'], target['objective']), ('新说明', '新目标'))
        for bad in ({'slot_id': 'slot_001', 'design_brief': 'x', 'objective': 'y'},
                    {'slot_id': 'missing', 'design_brief': 'x', 'objective': 'y'},
                    {'slot_id': 'slot_028', 'design_brief': '', 'objective': 'y'},
                    {'slot_id': 'slot_028', 'design_brief': 'x' * 2001, 'objective': 'y'},
                    {'slot_id': 'slot_028', 'design_brief': 'x', 'objective': 'y', 'kind': 'essay'}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                apply_slot_brief(plan(), bad)
        self.assertEqual(apply_slot_brief(plan(), None), plan())


class PreconditionTests(unittest.TestCase):
    def test_only_the_current_completed_pdf_job_passes(self):
        self.assertIsNone(validate_preconditions(session(), job()))
        for change in ({'status': 'PARTIAL_FAILED'}, {'status': 'RUNNING'}, {'workbench_session_id': 'x'},
                       {'exam_id': 'x'}, {'reference_layout_snapshot': {'mode': 'native', 'structure_version': 2,
                                                                        'component_digest': 'c1'}},
                       {'reference_layout_snapshot': {'mode': 'pdf_components', 'structure_version': 3,
                                                      'component_digest': 'c1'}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_preconditions(session(), job(**change))
        for change in ({'workflow': {'generation_job_id': 'other'}}, {'task': {'id': 'other'}},
                       {'structure': {'version': 9, 'template_id': 't'}},
                       {'pdf_component_template': {'status': 'LOCKED', 'binding': {'digest': 'c1'}}}):
            broken = session()
            broken['state'].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_preconditions(broken, job())


if __name__ == '__main__':
    unittest.main()
