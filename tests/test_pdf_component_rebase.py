"""PDF binding may only be rebased onto a source-proven choice-kind revision."""
import copy
import unittest

from services.workbench.pdf_component_rebase import rebase_structure
from services.workbench.plan_resume_guard import digest


def structure(kind='multiple_choice', version=2):
    return {'schema_version': 1, 'template_id': 't', 'version': version,
            'header': {'title': '卷', 'total_score_x100': 4000, 'duration_minutes': 40,
                       'student_fields': [], 'source_region': None},
            'layout': {'paper_size': 'A4', 'columns': 1, 'font_size_pt': 11},
            'sections': [{'id': 's1', 'title': '一、选择题', 'score_x100': 4000, 'questions': [
                {'id': f'q{i}', 'number_label': str(i), 'kind': kind, 'score_x100': 200,
                 'source_pages': [1], 'answer_space': {'lines': None, 'height_mm': None}, 'children': []}
                for i in range(1, 4)]}],
            'material_groups': [], 'unresolved': []}


def binding(value):
    return {'version': 1, 'mode': 'pdf_components', 'source_sha256': 'a' * 64,
            'structure_digest': digest(value), 'question_slots': {'q1': 's1/q1'},
            'components': [{'id': 'c1', 'owner': 'q1'}], 'digest': ''}


def frozen(value):
    item = binding(value)
    item['digest'] = digest({k: v for k, v in item.items() if k != 'digest'})
    return item


def revise(value, ids, version=None):
    result = copy.deepcopy(value)
    for question in result['sections'][0]['questions']:
        if question['id'] in ids:
            question['kind'] = 'single_choice'
    if version is not None:
        result['version'] = version
    return result


def proof(ids=('q1',)):
    return {'section_ids': ['s1'], 'source_question_ids': list(ids),
            'reason': 'Original section explicitly requires exactly one option.'}


class RebaseTests(unittest.TestCase):
    def test_kind_only_revision_updates_identity_and_records_proof(self):
        old = structure()
        new = revise(old, {'q1'}, version=3)
        original = frozen(old)
        result = rebase_structure(original, old, new, proof())
        self.assertEqual(result['structure_digest'], digest(new))
        self.assertEqual(result['digest'], digest({k: v for k, v in result.items() if k != 'digest'}))
        self.assertEqual(result['structure_revision_proof'], proof())
        self.assertEqual(result['components'], original['components'])
        self.assertEqual(original['digest'], frozen(old)['digest'])  # input untouched
        self.assertIsNot(result, original)

    def test_any_change_beyond_the_proven_kinds_is_rejected(self):
        old = structure()
        new = revise(old, {'q1'}, version=3)
        other = copy.deepcopy(new)
        other['sections'][0]['questions'][1]['score_x100'] = 300
        with self.assertRaises(ValueError):
            rebase_structure(frozen(old), old, other, proof(['q1']))
        version = copy.deepcopy(new)
        version['version'] = 4
        with self.assertRaises(ValueError):
            rebase_structure(frozen(old), old, version, proof())
        added = copy.deepcopy(new)
        added['sections'][0]['questions'].append({**added['sections'][0]['questions'][0], 'id': 'q9'})
        with self.assertRaises(ValueError):
            rebase_structure(frozen(old), old, added, proof())

    def test_proof_must_match_leaf_multiple_to_single_questions(self):
        old = structure()
        new = revise(old, {'q1'}, version=3)
        for bad in (None, {}, {'source_question_ids': []}, {'source_question_ids': ['missing']},
                    {'source_question_ids': ['q1', 'q1']}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                rebase_structure(frozen(old), old, new, bad)
        with self.assertRaises(ValueError):
            rebase_structure(frozen(old), old, new, proof(['q1', 'q2']))
        with self.assertRaises(ValueError):
            rebase_structure(frozen(new), new, structure('multiple_choice', version=4), proof())
        bad_sections = {**proof(), 'section_ids': ['s1', 's1']}
        with self.assertRaises(ValueError):
            rebase_structure(frozen(old), old, new, bad_sections)

    def test_a_stale_binding_or_unproven_kind_is_rejected(self):
        old = structure()
        revised = revise(old, {'q1'}, version=3)
        with self.assertRaises(ValueError):
            rebase_structure({**frozen(old), 'structure_digest': '0' * 64}, old, revised, proof())
        with self.assertRaises(ValueError):
            rebase_structure({**frozen(old), 'digest': '0' * 64}, old, revised, proof())
        changed_before = structure('essay')
        with self.assertRaises(ValueError):
            rebase_structure(frozen(changed_before), changed_before, revised, proof())


if __name__ == '__main__':
    unittest.main()
