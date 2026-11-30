"""Reference headings and missing bylines do not override approved subject scope."""
import unittest

from services.blueprint.planner import bind_design, planning_input
from tests.test_planner_agent import fixture


class PlannerTemplatePolicyTests(unittest.TestCase):
    def test_input_distinguishes_structure_from_reference_heading_content(self):
        spec, skeleton, _ = fixture()
        payload = planning_input(spec, skeleton)
        rule = payload['counting_policy']['section_content_rule']
        self.assertIn('栏目名称', rule)
        self.assertIn('allowed_knowledge_ids', rule)
        self.assertIn('design_brief', rule)
        self.assertIn('分值', rule)

    def test_missing_teacher_names_are_deferred_without_inventing_them(self):
        spec, skeleton, _ = fixture()
        payload = planning_input(spec, skeleton)
        rule = payload['counting_policy']['byline_rule']
        self.assertIn('summary', rule)
        self.assertIn('不编造', rule)
        self.assertIn('不列入conflicts', rule)

    def test_reference_heading_allows_in_scope_design_without_changing_structure(self):
        spec, skeleton, design = fixture()
        slot = skeleton['slots'][0]
        slot['section_title'] = '名著阅读'
        design['slots'][0]['design_brief'] = '按教师指定范围考查该课已学内容，沿用参考卷本题分值和题型。'
        plan = bind_design(skeleton, design, {'run_id': 'offline-policy'})
        self.assertEqual(plan['slots'][0]['section_title'], '名著阅读')
        self.assertEqual(plan['slots'][0]['score_x100'], slot['score_x100'])
        self.assertEqual(plan['slots'][0]['knowledge_ids'], design['slots'][0]['knowledge_ids'])

    def test_real_conflict_is_still_rejected(self):
        _, skeleton, design = fixture()
        design['conflicts'] = ['教师的两项明确范围要求无法同时满足']
        with self.assertRaisesRegex(ValueError, '规划约束冲突'):
            bind_design(skeleton, design, {})
