"""Deterministic reference-major layout profile extraction and freeze wiring."""
import io
import unittest
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from docx.shared import Cm

from services.draft_first.layout_profile import (build_layout_preferences,
                                                 extract_layout_profile,
                                                 layout_fingerprint, layout_version)
from services.draft_first.docx_helpers import new_document


def _landscape_two_column_docx():
    document = Document()
    section = document.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width, section.page_height = Cm(29.7), Cm(21)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Cm(1.5)
    cols = section._sectPr.xpath('./w:cols')[0]
    cols.set(qn('w:num'), '2')
    cols.set(qn('w:space'), '720')
    run = document.add_paragraph('拼音练习').add_run('正文')
    run.font.name = 'SimSun'
    rfonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    rfonts.set(qn('w:eastAsia'), 'MS Mincho')
    raw = io.BytesIO()
    document.save(raw)
    return raw.getvalue()


class LayoutProfileTests(unittest.TestCase):
    def test_landscape_two_column_profile_is_ready(self):
        data = _landscape_two_column_docx()
        profile = extract_layout_profile(data, {'template_id': 't1', 'source_revision': 'r1',
                                                'original_sha256': 'abc'})
        self.assertEqual(profile['strategy'], 'reference_major_layout_v1')
        self.assertEqual(profile['status'], 'READY')
        first = profile['sections'][0]
        self.assertEqual(first['orientation'], 'landscape')
        self.assertEqual(first['native_columns'], 2)
        self.assertEqual(first['column_spacing_pt'], 36.0)
        self.assertGreater(first['page_size_mm']['width'], first['page_size_mm']['height'])

    def test_tables_are_reported_separately_from_native_columns(self):
        document = Document()
        table = document.add_table(rows=2, cols=3)
        table.cell(1, 0).merge(table.cell(1, 1))
        raw = io.BytesIO()
        document.save(raw)
        profile = extract_layout_profile(raw.getvalue(), {'template_id': 't2',
                                                          'source_revision': None,
                                                          'original_sha256': 'def'})
        self.assertEqual(len(profile['tables']), 1)
        self.assertTrue(profile['tables'][0]['merged_cells'])
        self.assertEqual(profile['tables'][0]['columns_defined'], True)

    def test_fonts_preserve_declared_faces_and_report_substitution_hints(self):
        profile = extract_layout_profile(_landscape_two_column_docx(),
                                         {'template_id': 't3', 'source_revision': 'r3',
                                          'original_sha256': 'ghi'})
        self.assertIn('SimSun', profile['fonts']['referenced'])
        self.assertNotIn('SimSun', profile['fonts']['aliased'])
        self.assertIn('MS Mincho', profile['fonts']['needs_substitution'])

    def test_empty_geometry_is_never_claimed_as_identified(self):
        preferences = build_layout_preferences({'template_id': 't4',
                                                'layout': {'paper_size': None, 'columns': None}})
        self.assertEqual(preferences['source'], 'reference_major_layout_v1')
        self.assertEqual(preferences['layout_status'], 'UNKNOWN')
        self.assertIsNone(preferences['paper_size'])
        self.assertIsNone(preferences['columns'])
        self.assertTrue(preferences['reference_notes'])
        self.assertNotIn('layout_profile', preferences)

    def test_layout_profile_applies_real_page_setup_to_document(self):
        data = _landscape_two_column_docx()
        profile = extract_layout_profile(data, {'template_id': 't5', 'source_revision': 'r5',
                                                'original_sha256': 'jkl'})
        spec = {'layout_preferences': build_layout_preferences(
            {'template_id': 't5', 'layout': {}}, docx_bytes=data,
            source_refs={'template_id': 't5', 'source_revision': 'r5', 'original_sha256': 'jkl'}),
            'duration_minutes': 40, 'purpose': 'review'}
        document = new_document(spec, '标题', '副标题')
        section = document.sections[0]
        self.assertAlmostEqual(section.page_width.cm, 29.7, places=1)
        self.assertAlmostEqual(section.page_height.cm, 21.0, places=1)
        cols = section._sectPr.xpath('./w:cols')[0]
        self.assertEqual(cols.get(qn('w:num')), '2')

    def test_standard_preferences_preserve_existing_behaviour(self):
        spec = {'layout_preferences': {'paper_size': 'A3', 'columns': 2},
                'duration_minutes': 60, 'purpose': 'formal'}
        document = new_document(spec, '标题', '副标题')
        self.assertAlmostEqual(document.sections[0].page_width.cm, 29.7, places=1)
        self.assertAlmostEqual(document.sections[0].page_height.cm, 42.0, places=1)

    def test_layout_version_binds_reference_layout_hash(self):
        data = _landscape_two_column_docx()
        prefs = build_layout_preferences({'template_id': 't6', 'layout': {}}, docx_bytes=data,
                                          source_refs={'template_id': 't6', 'source_revision': None,
                                                       'original_sha256': 'z'})
        version = layout_version(prefs)
        self.assertTrue(version.startswith('reference_major_layout_v1:'))
        self.assertEqual(version.split(':')[1], prefs['layout_profile']['layout_hash'])

    def test_layout_version_standard_is_not_a_bare_strategy(self):
        self.assertEqual(layout_version({'source': 'standard_draft_v1', 'paper_size': 'A4', 'columns': 1}),
                         'standard_draft_v1:A4:1')
        self.assertNotEqual(layout_version({'source': 'standard_draft_v1', 'paper_size': 'A3', 'columns': 2}),
                            'standard_draft_v1')

    def test_layout_fingerprint_is_audit_ready(self):
        data = _landscape_two_column_docx()
        prefs = build_layout_preferences({'template_id': 't7', 'layout': {}}, docx_bytes=data,
                                          source_refs={'template_id': 't7', 'source_revision': None,
                                                       'original_sha256': 'w'})
        fingerprint = layout_fingerprint(prefs)
        self.assertEqual(fingerprint['status'], prefs['layout_profile']['status'])
        self.assertEqual(fingerprint['layout_hash'], prefs['layout_profile']['layout_hash'])
        self.assertTrue(fingerprint['version'].startswith('reference_major_layout_v1:'))


if __name__ == '__main__':
    unittest.main()