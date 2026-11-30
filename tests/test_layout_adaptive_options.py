from unittest import TestCase
from docx import Document
from docx.oxml import OxmlElement
from services.draft_first.template_choice_layout import configure_reference_options
from services.draft_first.choice_layout import render_options


def option_nodes(lengths, kind='option'):
    nodes = []
    for i, length in enumerate(lengths):
        nodes.append({'node_id': str(i), 'parent_id': 'q', 'kind': kind, 'order': i,
                      'number_label': chr(65 + i), 'text': '中' * length})
    return nodes


class AdaptiveOptions(TestCase):
    def test_math_only_and_mixed_source_rows_enable_adaptive_layout(self):
        document = Document()
        blocks = {}
        for i, text in enumerate(['A．\tB．\tC．\tD．', 'A．甲\tB．乙', 'C．丙\tD．丁']):
            p = document.add_paragraph(text)
            if i == 0:
                p._p.append(OxmlElement('m:oMath'))
            blocks[str(i)] = p._p
        proposal = {'source_blocks': [{'block_id': key, 'role': 'replaced_content'} for key in blocks]}
        configure_reference_options(document, blocks, proposal,
                                    {'body': {'family': '宋体', 'size_pt': 10.5, 'bold': False}})
        self.assertTrue(document._reference_adaptive_options)
        self.assertEqual(document._reference_option_widths, (2, 4))
        # Overflow no longer compromises to two columns: any option past one line goes to
        # a single column (four rows for four options).
        for length, expected in [(1, 4), (14, 1), (50, 1)]:
            nodes = option_nodes([length] * 4)
            self.assertTrue(render_options(document, {'nodes': nodes}, {'node_id': 'q'}, columns='adaptive'))
            self.assertEqual(len(document.tables[-1].columns), expected)
            self.assertEqual(len(document.tables[-1]._tbl.xpath('.//w:bookmarkStart')), 4)

    def test_fixed_two_column_source_stays_when_short_and_falls_to_one_when_long(self):
        document = Document()
        document._reference_option_style = {'family': '宋体', 'size_pt': 12.0, 'bold': False}
        for lengths, expected in [([4] * 4, 2), ([24] * 4, 1)]:
            self.assertTrue(render_options(document, {'nodes': option_nodes(lengths)}, {'node_id': 'q'}, columns=2))
            table = document.tables[-1]
            self.assertEqual(len(table.columns), expected)
            self.assertEqual(len(table._tbl.xpath('.//w:bookmarkStart')), 4)

    def test_natural_one_row_overflow_goes_single_column(self):
        document = Document()
        document._reference_option_style = {'family': '宋体', 'size_pt': 12.0, 'bold': False}
        self.assertTrue(render_options(document, {'nodes': option_nodes([40] * 4)}, {'node_id': 'q'}))
        self.assertEqual(len(document.tables[-1].columns), 1)

    def test_explicit_newline_and_formula_force_single_column(self):
        document = Document()
        document._reference_option_style = {'family': '宋体', 'size_pt': 12.0, 'bold': False}
        for bad in ['A\nB', 'x = $\\frac12$']:
            nodes = option_nodes([2, 2, 2, 2])
            nodes[0]['text'] = bad
            self.assertTrue(render_options(document, {'nodes': nodes}, {'node_id': 'q'}, columns=4))
            self.assertEqual(len(document.tables[-1].columns), 1)

    def test_option_with_child_image_falls_back_to_vertical_paragraphs(self):
        document = Document()
        nodes = option_nodes([3, 3, 3, 3])
        nodes.append({'node_id': 'img', 'parent_id': '0', 'kind': 'image', 'order': 0,
                      'number_label': None, 'text': ''})
        self.assertFalse(render_options(document, {'nodes': nodes}, {'node_id': 'q'}, columns=2))
        self.assertEqual(len(document.tables), 0)