"""Textbook facts come from the repository; no model/network or private files."""
import unittest
from unittest.mock import patch

from services.curriculum.models import TextbookMaterial
from services.curriculum.search_context import curriculum_service, validate_search_context, validate_search_purpose


def book(**changes):
    values = {'id': 'book-1', 'title': '高中语文统编版高一必修 上册', 'dims': {
        'zxxxd': {'id': 'stage-1', 'name': '高中'}, 'zxxxk': {'id': 'subject-1', 'name': '语文'},
        'zxxnj': {'id': 'grade-1', 'name': '高一'}, 'zxxbb': {'id': 'edition-1', 'name': '统编版'},
        'zxxcc': {'id': 'volume-1', 'name': '必修 上册'}, 'zxxxjjc': {'name': '新教材'},
    }}
    values.update(changes)
    return TextbookMaterial(**values)


class SearchCurriculumContextTests(unittest.TestCase):
    def test_names_and_ids_map_to_same_real_catalog_snapshot(self):
        by_name = {'textbook_id': 'book-1', 'subject': '语文', 'grade': '高一', 'volume': '必修 上册'}
        by_id = {'textbook_id': 'book-1', 'subject': 'subject-1', 'grade': 'grade-1', 'volume': 'volume-1'}
        with patch.object(curriculum_service.repo, 'get_material_by_id', return_value=book()):
            result = validate_search_context(by_name)
            self.assertEqual(result, validate_search_context(by_id))
            self.assertEqual(result, validate_search_context({**result, 'textbook_title': '伪造名称'}))
        self.assertEqual(result['stage_code'], 'senior')
        self.assertEqual(result['textbook_generation'], '新教材')
        self.assertEqual(result['match_warnings'], [])

    def test_unknown_hidden_and_wrong_axes_are_rejected(self):
        valid = {'textbook_id': 'book-1', 'subject': '语文', 'grade': '高一', 'volume': '必修 上册'}
        for material in (None, book(is_visible=False)):
            with patch.object(curriculum_service.repo, 'get_material_by_id', return_value=material), self.assertRaises(ValueError):
                validate_search_context(valid)
        with patch.object(curriculum_service.repo, 'get_material_by_id', return_value=book()):
            for key, value in [('subject', '数学'), ('grade', '七年级'), ('volume', '必修 下册')]:
                with self.subTest(key=key), self.assertRaises(ValueError):
                    validate_search_context({**valid, key: value})

    def test_missing_high_school_grade_stays_explicitly_unverified(self):
        material = book()
        material.dims.pop('zxxnj')
        material.dims.pop('zxxxjjc')
        with patch.object(curriculum_service.repo, 'get_material_by_id', return_value=material), \
                patch.object(curriculum_service.repo, 'get_all_materials', return_value=[]):
            value = validate_search_context({'textbook_id': 'book-1', 'subject': '语文', 'grade': '高二', 'volume': '必修 上册'})
            with self.assertRaises(ValueError):
                validate_search_context({'textbook_id': 'book-1', 'subject': '语文', 'grade': '六年级', 'volume': '必修 上册'})
        self.assertEqual(value['grade'], '高二')
        self.assertIsNone(value['grade_id'])
        self.assertIsNone(value['textbook_grade'])
        self.assertEqual(value['grade_match'], 'teacher_selected_unverified')
        self.assertEqual(len(value['match_warnings']), 2)

    def test_five_four_labels_are_preserved_and_purpose_uses_spec_contract(self):
        material = book()
        material.dims['zxxxd'] = {'id': 'stage-54', 'name': '初中（五•四学制）'}
        material.dims['zxxnj'] = {'id': 'grade-6', 'name': '六年级'}
        with patch.object(curriculum_service.repo, 'get_material_by_id', return_value=material):
            result = validate_search_context({'textbook_id': 'book-1', 'subject': '语文', 'grade': '六年级', 'volume': '必修 上册'})
        self.assertEqual(result['stage'], '初中（五•四学制）')
        self.assertEqual(result['grade'], '六年级')
        self.assertEqual(result['stage_code'], 'junior')
        self.assertEqual(validate_search_purpose('review'), 'review')
        with self.assertRaises(ValueError):
            validate_search_purpose('unapproved-purpose')


if __name__ == '__main__':
    unittest.main()
