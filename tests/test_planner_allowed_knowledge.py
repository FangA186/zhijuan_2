"""The planner sees the same approved identifiers that bind_design enforces."""
import unittest

from services.blueprint.planner import allowed_knowledge_ids, planning_input
from services.blueprint.rules import resolve_cognitive_target


class PlannerAllowedKnowledgeTests(unittest.TestCase):
    def test_language_targets_do_not_inherit_arithmetic_or_fixed_argumentative_genre(self):
        for subject in ('语文', 'zh', '英语', 'english'):
            self.assertNotIn('运算', resolve_cognitive_target('fill_blank', 0, 4, subject))
            self.assertIn('教师文体', resolve_cognitive_target('essay', 0, 1, subject))
        self.assertIn('运算', resolve_cognitive_target('fill_blank', 0, 4, '数学'))
    def test_shared_material_difficulty_uses_parent_units_and_separate_leaf_count(self):
        spec = {'subject_code': 'zh', 'sections': [{'id': 's', 'topics': []}],
                'taught_scope': {'excluded_topics': []}, 'difficulty_distribution': {'medium': 100}}
        slots = [{'slot_id': f'q{i}', 'section_id': 's', 'knowledge_ids': ['教师作文要求'],
                  **({'child_slots': [{'slot_id': f'q{i}-1'}, {'slot_id': f'q{i}-2'}]} if i < 3 else {})}
                 for i in range(1, 4)]
        result = planning_input(spec, {'slots': slots, 'difficulty_distribution': {'medium': 3}})
        self.assertEqual([s['slot_id'] for s in result['slots']], ['q1', 'q2', 'q3'])
        self.assertEqual(result['counting_policy']['top_level_slot_count'], 3)
        self.assertEqual(result['counting_policy']['leaf_question_count'], 5)
        self.assertEqual(result['counting_policy']['spec_difficulty_distribution_unit'], 'percentage')
        self.assertEqual(result['difficulty_quotas'], {'medium': 3})

    def test_language_aliases_are_explicit_in_model_input(self):
        spec = {'subject_code': 'zh', 'sections': [{'id': 'poetry', 'topics': []}, {'id': 'essay', 'topics': []}],
                'taught_scope': {'excluded_topics': []}}
        slots = [{'slot_id': 'q1', 'section_id': 'poetry', 'knowledge_ids': ['古诗文篇目：《赤壁赋》苏轼']},
                 {'slot_id': 'q2', 'section_id': 'essay', 'knowledge_ids': ['教师作文要求']}]
        result = planning_input(spec, {'slots': slots, 'difficulty_distribution': {'medium': 2}})
        for source, visible in zip(slots, result['slots'], strict=True):
            self.assertEqual(set(visible['allowed_knowledge_ids']), allowed_knowledge_ids(spec, source))
            self.assertEqual(visible['allowed_knowledge_ids'], source['knowledge_ids'])

    def test_sections_exclusions_and_english_trusted_scope_are_not_bypassed(self):
        spec = {'subject_code': 'math', 'sections': [{'id': 's', 'topics': ['代数', '排除项']}],
                'taught_scope': {'excluded_topics': ['排除项']}}
        slot = {'section_id': 's', 'knowledge_ids': ['非法考点']}
        self.assertEqual(allowed_knowledge_ids(spec, slot), {'代数'})
        spec['sections'][0]['topics'] = []
        self.assertEqual(allowed_knowledge_ids(spec, slot), set())
        spec['subject_code'] = 'en'
        self.assertEqual(allowed_knowledge_ids(spec, slot), set())
        spec['english_constraints'] = {'vocabulary': ['school']}
        slot['knowledge_ids'] = ['英语词汇范围']
        self.assertEqual(allowed_knowledge_ids(spec, slot), {'英语词汇范围'})


if __name__ == '__main__':
    unittest.main()
