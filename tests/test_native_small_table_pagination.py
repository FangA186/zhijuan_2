"""Trusted blank answer cells do not block bounded same-leaf table pagination."""
import copy
import unittest
from lxml import etree as ET
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_pagination import apply_native_pagination
from tests.native_pagination_fixtures import Fixture, keep


def small_table(*, blank_owner='source'):
    fixture = Fixture()
    prior = fixture.paragraph(fixture.body, 'question_stem', owner='previous', target='other')
    prefix = [fixture.paragraph(fixture.body, role) for role in ('question_heading', 'question_stem', 'question_heading')]
    table = fixture.table([['table_header', 'table_header'], ['row_label', 'blank'],
                           ['row_label', 'blank'], ['row_label', 'table_cell']])
    for entry in fixture.entries:
        if entry['action'] == 'replace':
            selector = entry['selectors'][0]
            if fixture.components[selector]['role'] == 'blank':
                entry.update(action='blank', selectors=[], answer_space_for=blank_owner)
    return fixture, prior, prefix, table


class SmallTableTests(unittest.TestCase):
    def test_blank_answer_cells_and_three_prefixes_form_only_one_leaf_block(self):
        fixture, prior, prefix, table = small_table()
        before_text = ''.join(fixture.root.xpath('//w:t/text()', namespaces=NS))
        report = apply_native_pagination(*fixture.args())
        self.assertTrue(report['tables'][0]['small_leaf_table'])
        self.assertEqual(report['tables'][0]['prefix_paragraphs'], ['xml-p2', 'xml-p3', 'xml-p4'])
        self.assertIsNone(keep(prior))
        self.assertTrue(all(keep(p) == '1' for p in prefix))
        paragraphs = list(table.iter(q('p')))
        self.assertEqual([keep(p) for p in paragraphs], ['1'] * (len(paragraphs) - 1) + ['0'])
        self.assertEqual(''.join(fixture.root.xpath('//w:t/text()', namespaces=NS)), before_text)

    def test_different_answer_owner_or_one_untrusted_paragraph_blocks_that_data_row(self):
        fixture, _, _, table = small_table(blank_owner='unrelated')
        self.assertEqual(apply_native_pagination(*fixture.args())['tables'], [])
        fixture, _, _, table = small_table()
        blank = next(e for e in fixture.entries if e.get('answer_space_for'))
        blank['answer_space_for'] = None
        self.assertEqual(apply_native_pagination(*fixture.args())['tables'], [])
        fixture, _, _, table = small_table()
        cell = table.findall('w:tr', NS)[1].findall('w:tc', NS)[1]
        ET.SubElement(cell, q('p'))
        self.assertEqual(apply_native_pagination(*fixture.args())['tables'], [])

    def test_field_symbol_or_picture_in_blank_cell_is_not_ignored(self):
        for tag in ('fldChar', 'sym', 'drawing', 'object'):
            fixture, _, _, table = small_table()
            cell = table.findall('w:tr', NS)[1].findall('w:tc', NS)[1]
            run = cell.find('w:p/w:r', NS)
            ET.SubElement(run, q(tag))
            self.assertEqual(apply_native_pagination(*fixture.args())['tables'], [])

    def test_small_table_different_leaf_or_parent_is_not_locked_whole(self):
        for invalid in ('different_leaf', 'parent'):
            fixture, _, _, table = small_table()
            if invalid == 'parent':
                fixture.questions = [{'local_id': 'leaf', 'children': [{'local_id': 'child', 'children': []}]}]
            else:
                last = fixture.entries[-1]['selectors'][0]
                fixture.aliases[last] = 'other/prompt/99'
            report = apply_native_pagination(*fixture.args())
            self.assertFalse(report['tables'][0]['small_leaf_table'])
            self.assertTrue(all(keep(p) is None for p in list(table.findall('w:tr', NS)[2].iter(q('p')))))

    def test_short_prefix_limits_stop_at_long_paragraph_hardbreak_or_four(self):
        fixture = Fixture()
        prefix = [fixture.paragraph(fixture.body, 'question_stem') for _ in range(6)]
        fixture.table([['table_header'], ['table_cell']])
        report = apply_native_pagination(*fixture.args())
        self.assertEqual(len(report['tables'][0]['prefix_paragraphs']), 4)
        self.assertIsNone(keep(prefix[1]))
        fixture, _, prefix, _ = small_table()
        prefix[1].find('w:r/w:t', NS).text = 'x' * 81
        report = apply_native_pagination(*fixture.args())
        self.assertEqual(report['tables'][0]['prefix_paragraphs'], ['xml-p4'])
        self.assertIsNone(keep(prefix[0]))
        fixture, _, prefix, _ = small_table()
        ET.SubElement(ET.SubElement(prefix[1], q('pPr')), q('pageBreakBefore'))
        self.assertEqual(apply_native_pagination(*fixture.args())['tables'][0]['prefix_paragraphs'], ['xml-p4'])


if __name__ == '__main__': unittest.main()
