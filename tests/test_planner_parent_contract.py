"""Planner input mirrors exact parent slots without changing the global/provider schema."""
import copy
import unittest
from jsonschema import Draft202012Validator

from services.blueprint.planner import SCHEMA, bind_design, planning_input


class PlannerParentContractTests(unittest.TestCase):
    def fixture(self, slot_id='slot_001'):
        spec = {'subject_code': 'zh', 'sections': [{'id': 's', 'topics': ['文本理解']}],
                'taught_scope': {'excluded_topics': [], 'permitted_methods': []}}
        skeleton = {'canonical_spec': spec, 'difficulty_distribution': {'medium': 1},
                    'slots': [{'slot_id': slot_id, 'section_id': 's', 'kind': 'material_group',
                               'child_slots': [{'template_slot_id': 'leaf_1'}, {'template_slot_id': 'leaf_2'}]}]}
        item = {'slot_id': slot_id, 'knowledge_ids': ['文本理解'], 'difficulty': 'medium',
                'cognitive_target': '理解文本', 'design_brief': '围绕公开材料设计文本理解任务', 'rationale': '符合教师批准范围'}
        return spec, skeleton, {'summary': '按教师已确认范围规划材料阅读任务', 'conflicts': [], 'slots': [item]}

    def test_one_parent_two_leaves_only_parent_id_is_allowed(self):
        spec, skeleton, design = self.fixture()
        payload = planning_input(spec, skeleton)
        slots = payload['output_schema']['properties']['slots']
        self.assertEqual(payload['expected_top_level_slot_ids'], ['slot_001'])
        self.assertEqual((slots['minItems'], slots['maxItems']), (1, 1))
        self.assertEqual(slots['items']['properties']['slot_id']['enum'], ['slot_001'])
        self.assertEqual(payload['counting_policy']['leaf_question_count'], 2)
        Draft202012Validator(payload['output_schema']).validate(design)
        design['slots'].append({**design['slots'][0], 'slot_id': 'slot_002'})
        self.assertTrue(list(Draft202012Validator(payload['output_schema']).iter_errors(design)))
        with self.assertRaisesRegex(ValueError, '规划题槽缺失'):
            bind_design(skeleton, design, {})

    def test_independent_requests_do_not_mutate_global_schema(self):
        before = copy.deepcopy(SCHEMA)
        first = planning_input(*self.fixture()[:2])
        second = planning_input(*self.fixture('other_parent')[:2])
        self.assertEqual(second['expected_top_level_slot_ids'], ['other_parent'])
        first['output_schema']['properties']['slots']['items']['properties']['slot_id']['enum'].append('poison')
        self.assertEqual(second['output_schema']['properties']['slots']['items']['properties']['slot_id']['enum'],
                         ['other_parent'])
        self.assertEqual(SCHEMA, before)
