"""Repeated header flags require a bounded, leading, source-proven header-only prefix."""
import copy
import unittest
from lxml import etree as ET
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_pagination import apply_native_pagination
from tests.native_pagination_fixtures import Fixture, keep


class TablePaginationTests(unittest.TestCase):
    def test_two_header_rows_repeat_then_first_data_terminates_and_other_data_stays_unlocked(self):
        fixture = Fixture()
        table = fixture.table([['table_header', 'table_header'], ['table_header', 'table_header'],
                               ['row_label', 'table_cell'], ['rating', 'table_cell'], ['table_cell', 'table_cell']])
        before = copy.deepcopy(fixture.root)
        report = apply_native_pagination(*fixture.args())
        rows = table.findall('w:tr', NS)
        self.assertEqual(report['tables'][0]['header_rows'], [0, 1])
        self.assertEqual([r.find('w:trPr/w:tblHeader', NS) is not None for r in rows], [True, True, False, False, False])
        self.assertTrue(all(keep(p) == '1' for r in rows[:2] for p in r.iter(q('p'))))
        self.assertEqual([keep(p) for p in rows[2].iter(q('p'))], ['1', '0'])
        self.assertTrue(all(keep(p) is None for row in rows[3:] for p in row.iter(q('p'))))
        for root in (before, fixture.root):
            for prop in root.xpath('//w:keepNext|//w:tblHeader', namespaces=NS): prop.getparent().remove(prop)
            for prop in root.xpath('//w:pPr|//w:trPr', namespaces=NS):
                if len(prop) == 0: prop.getparent().remove(prop)
        self.assertEqual(ET.tostring(before), ET.tostring(fixture.root))

    def test_mixed_header_data_single_row_q20_cannot_be_repeated(self):
        fixture = Fixture(); table = fixture.table([['table_header', 'table_cell', 'rating']])
        before = ET.tostring(fixture.root)
        self.assertEqual(apply_native_pagination(*fixture.args())['tables'], [])
        self.assertEqual(before, ET.tostring(fixture.root))
        self.assertIsNone(table.find('w:tr/w:trPr/w:tblHeader', NS))

    def test_only_leading_prefix_and_at_most_four_header_rows_can_repeat(self):
        for roles in ([['table_cell'], ['table_header'], ['table_cell']],
                      [['table_header']] * 5 + [['table_cell']], [['table_header']]):
            fixture = Fixture(); fixture.table(roles)
            before = ET.tostring(fixture.root)
            self.assertEqual(apply_native_pagination(*fixture.args())['tables'], [])
            self.assertEqual(before, ET.tostring(fixture.root))

    def test_wrong_table_coordinate_or_other_role_prevents_header_classification(self):
        for invalid in ('coordinates', 'response_blank', 'option', 'rating'):
            fixture = Fixture(); fixture.table([['table_header', 'table_header'], ['table_cell', 'table_cell']])
            value = next(iter(fixture.components.values()))
            if invalid == 'coordinates': value['table_coordinates']['table'] = 9
            else: value['role'] = invalid
            self.assertEqual(apply_native_pagination(*fixture.args())['tables'], [])

    def test_empty_merged_continuation_without_public_atom_does_not_erase_real_header_proof(self):
        fixture = Fixture(); table = fixture.table([['table_header'], ['table_cell']])
        cell = ET.SubElement(table.find('w:tr', NS), q('tc'))
        ET.SubElement(ET.SubElement(cell, q('tcPr')), q('vMerge'))
        p = ET.SubElement(cell, q('p'))
        fixture.paragraphs['xml-p3'] = p
        fixture.entries.append({'paragraph_id': 'xml-p3', 'action': 'blank', 'selectors': [], 'images': {}})
        self.assertEqual(apply_native_pagination(*fixture.args())['tables'][0]['header_rows'], [0])

    def test_short_same_owner_caption_kept_but_no_blank_or_material_chain_is_added(self):
        for role, owner, expected in [('material_title', 'source', True), ('question_heading', 'source', True),
                                     ('passage', 'source', False), ('material_title', 'different', False)]:
            fixture = Fixture(); caption = fixture.paragraph(fixture.body, role, owner=owner)
            fixture.table([['table_header']] + [['table_cell']] * 4)
            report = apply_native_pagination(*fixture.args())
            self.assertEqual(keep(caption) == '1', expected)
            self.assertEqual(report['tables'][0]['caption'] is not None, expected)

    def test_default_v1_none_evidence_leaves_every_property_unchanged(self):
        fixture = Fixture(); fixture.table([['table_header'], ['table_cell']])
        before = ET.tostring(fixture.root)
        args = list(fixture.args()); args[4] = args[5] = None
        self.assertEqual(apply_native_pagination(*args)['tables'], [])
        self.assertEqual(ET.tostring(fixture.root), before)


if __name__ == '__main__': unittest.main()
