"""Missing totals are derived from resolved leaves; confirmed totals remain binding."""
import copy
import unittest
from services.workbench.template_completion import apply_completion
from services.workbench.template_binding import project_structure
from tests.test_template_completion import completion_fixture


class TemplateCompletionTotalsTests(unittest.TestCase):
    def missing_totals(self):
        raw, proposal = completion_fixture()
        raw['header']['total_score_x100'] = None
        raw['sections'][0]['score_x100'] = None
        raw['unresolved'] = [{'field': key, 'reason': '未识别'} for key in (
            'header.total_score_x100', 'sections[].score_x100',
            'sections[].questions[].score_x100', 'layout.paper_size')]
        return raw, proposal

    def test_derives_missing_aggregates_and_removes_only_resolved_score_notes(self):
        raw, proposal = self.missing_totals()
        before = copy.deepcopy(raw)
        result = apply_completion(raw, proposal, expected_total_score_x100=200)
        self.assertEqual(result['header']['total_score_x100'], 200)
        self.assertEqual(result['sections'][0]['score_x100'], 200)
        self.assertEqual(result['unresolved'], [{'field': 'layout.paper_size', 'reason': '未识别'}])
        self.assertEqual(raw, before)
        _, issues = project_structure(result)
        self.assertFalse([x for x in issues if x.get('blocking')])

    def test_confirmed_total_is_a_constraint_not_default_or_leaf_reallocation(self):
        raw, proposal = self.missing_totals()
        for total in (201, 10000, True, 0):
            with self.subTest(total=total), self.assertRaises(ValueError):
                apply_completion(raw, proposal, expected_total_score_x100=total)

    def test_known_section_and_header_conflicts_fail(self):
        for node in ('section', 'header'):
            raw, proposal = self.missing_totals()
            target = raw['header'] if node == 'header' else raw['sections'][0]
            target['total_score_x100' if node == 'header' else 'score_x100'] = 201
            with self.subTest(node=node), self.assertRaises(ValueError):
                apply_completion(raw, proposal, expected_total_score_x100=200)

    def test_nested_parent_is_derived_but_known_parent_is_immutable(self):
        raw, proposal = self.missing_totals()
        section = raw['sections'][0]
        parent = copy.deepcopy(section['questions'][0])
        parent.update(id='parent', kind='composite', score_x100=None,
                      children=section['questions'])
        section['questions'] = [parent]
        result = apply_completion(raw, proposal, expected_total_score_x100=200)
        self.assertEqual(result['sections'][0]['questions'][0]['score_x100'], 200)
        parent['score_x100'] = 201
        with self.assertRaises(ValueError):
            apply_completion(raw, proposal, expected_total_score_x100=200)

    def test_known_score_review_note_is_preserved(self):
        raw, proposal = completion_fixture()
        raw['unresolved'] = [{'field': 'header.total_score_x100', 'reason': '人工核对推断值'}]
        result = apply_completion(raw, proposal, expected_total_score_x100=200)
        self.assertEqual(result['unresolved'], raw['unresolved'])


if __name__ == '__main__':
    unittest.main()
