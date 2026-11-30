"""Deterministic identity repair for structure output; no content is dropped."""
import copy
import unittest

from services.workbench.structure_identifiers import normalize_duplicate_section_ids
from services.workbench.structures import validate_structure

BASE = {
    'schema_version': 1, 'template_id': 't-1', 'version': 1, 'unresolved': [],
    'header': {'title': '测试卷', 'source_region': None, 'student_fields': ['姓名'],
               'duration_minutes': 90, 'total_score_x100': 2000},
    'layout': {'columns': 1, 'paper_size': 'A4', 'font_size_pt': None},
    'material_groups': [],
    'sections': [
        {'id': 'listening', 'title': '一、听力', 'score_x100': 1000, 'questions': [
            {'id': 'q1', 'kind': 'single_choice', 'number_label': '1', 'score_x100': 1000,
             'children': [], 'material_group_id': None, 'answer_space': {'lines': None, 'height_mm': None},
             'source_pages': [1]}]},
        {'id': 'listening', 'title': '二、阅读', 'score_x100': 1000, 'questions': [
            {'id': 'q2', 'kind': 'short_answer', 'number_label': '2', 'score_x100': 1000,
             'children': [], 'material_group_id': None, 'answer_space': {'lines': None, 'height_mm': None},
             'source_pages': [2]}]},
    ],
}


class IdentityRepairTests(unittest.TestCase):
    def test_duplicate_section_id_is_renamed_and_both_sections_kept(self):
        value = normalize_duplicate_section_ids(copy.deepcopy(BASE))
        ids = [section['id'] for section in value['sections']]
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(set(ids)), 2)
        self.assertEqual(value['sections'][1]['title'], '二、阅读')
        self.assertEqual(len(value['sections'][1]['questions']), 1)
        validate_structure(value)

    def test_unique_ids_are_untouched(self):
        value = copy.deepcopy(BASE)
        value['sections'][1]['id'] = 'reading'
        self.assertEqual(normalize_duplicate_section_ids(value), value)

    def test_missing_section_id_is_filled(self):
        value = copy.deepcopy(BASE)
        value['sections'][0].pop('id')
        value['sections'][1]['id'] = 'reading'
        normalized = normalize_duplicate_section_ids(value)
        self.assertEqual(normalized['sections'][0]['id'], 'section_1')


if __name__ == '__main__':
    unittest.main()
