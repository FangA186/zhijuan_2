"""Regression checks for evidence limits and explicit unsafe-layout findings."""
import copy
import unittest

from .compare import compare


def minimal_docx():
    return {'sections': [], 'tables': [], 'style_part_sha256': {},
            'direct_font_counts': {}, 'direct_size_halfpoint_counts': {},
            'native_ruby_count': 0, 'paragraphs': [], 'drawings': [],
            'package_media_sha256': {}, 'answer_marker_hits': [],
            'revision_counts': {'ins': 0}, 'comment_parts': []}


class ComparisonContractTests(unittest.TestCase):
    def test_identical_xml_never_awards_fidelity_score(self):
        source = minimal_docx()
        result = compare(source, copy.deepcopy(source), None, None)
        self.assertEqual(result['overall'], 'REVIEW')
        self.assertIsNone(result['score'])
        self.assertTrue(all(x['status'] == 'REVIEW' and x['score'] is None for x in result['rubric']))
        self.assertEqual(sum(x['weight'] for x in result['rubric']), 100)

    def test_answer_media_remnants_are_explicit_candidates(self):
        source, target = minimal_docx(), minimal_docx()
        source['package_media_sha256'] = {'word/media/answer.png': 'old-answer'}
        target['package_media_sha256'] = {'word/media/renamed.png': 'old-answer'}
        result = compare(source, target, None, None)
        self.assertEqual(result['facts']['old_answer_image_hashes_in_target_package'], ['old-answer'])
        self.assertTrue(any('answer image' in x for x in result['hard_failure_candidates']))

    def test_changed_table_rules_are_not_hidden_by_same_text_counts(self):
        source, target = minimal_docx(), minimal_docx()
        source['tables'] = [{'grid': [200, 200]}]
        target['tables'] = [{'grid': [100, 300]}]
        result = compare(source, target, None, None)
        self.assertFalse(result['facts']['tables_equal'])

    def test_page_boundary_and_background_image_findings_remain_visible(self):
        source = minimal_docx()
        baseline = {'measured_pages': 1, 'pages': [{'width_pt': 500, 'height_pt': 300}]}
        output = {'whole_pdf_pages': 1, 'pages': [{'width_pt': 500, 'height_pt': 300,
                   'glyphs_outside_page': [{'bbox': [-1, 1, 10, 12]}],
                   'whole_page_image_candidates': [{'page_area_fraction': 0.99}]}]}
        result = compare(source, copy.deepcopy(source), baseline, output)
        self.assertEqual(len(result['hard_failure_candidates']), 2)
        self.assertEqual(result['overall'], 'REVIEW')

    def test_sidebar_and_footer_do_not_make_an_empty_body_page_pass(self):
        source = minimal_docx()
        baseline = {'measured_pages': 1, 'pages': [{'width_pt': 500, 'height_pt': 300}]}
        output = {'whole_pdf_pages': 1, 'pages': [{'page': 1, 'width_pt': 500, 'height_pt': 300,
                  'glyphs_outside_page': [], 'whole_page_image_candidates': [],
                  'characters': 150, 'body_glyph_count': 0, 'blank_body_candidate': True}]}
        result = compare(source, copy.deepcopy(source), baseline, output)
        self.assertEqual(result['facts']['target_blank_body_pages'], [1])
        self.assertTrue(any('excluding margins' in x for x in result['hard_failure_candidates']))


if __name__ == '__main__':
    unittest.main()
