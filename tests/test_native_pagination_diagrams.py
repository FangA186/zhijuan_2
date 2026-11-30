"""Keep one diagram with its same-leaf stem, never an entire shared parent."""
import unittest
from lxml import etree as ET
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_pagination import apply_native_pagination
from tests.native_pagination_fixtures import Fixture, keep


class DiagramPaginationTests(unittest.TestCase):
    def test_same_owner_leaf_bounded_pair_sets_only_stem_one_and_image_zero(self):
        fixture = Fixture()
        stem = fixture.paragraph(fixture.body, 'question_stem')
        diagram = fixture.paragraph(fixture.body, 'diagram')
        later = fixture.paragraph(fixture.body, 'question_stem', owner='next', target='other')
        report = apply_native_pagination(*fixture.args())
        self.assertEqual(report['diagram_pairs'], [['xml-p1', 'xml-p2']])
        self.assertEqual([keep(p) for p in (stem, diagram, later)], ['1', '0', None])

    def test_parent_owner_or_different_source_or_projected_leaf_rejects_pair(self):
        for owner, target, parent in [('different', 'leaf', False), ('source', 'other', False), ('source', 'parent', True)]:
            fixture = Fixture()
            fixture.paragraph(fixture.body, 'question_stem', target='parent' if parent else 'leaf')
            fixture.paragraph(fixture.body, 'diagram', owner=owner, target=target)
            if parent: fixture.questions = [{'local_id': 'parent', 'children': [{'local_id': 'leaf', 'children': []}]}]
            self.assertEqual(apply_native_pagination(*fixture.args())['diagram_pairs'], [])

    def test_blank_table_material_or_hard_pagebreak_prevents_joining(self):
        for boundary in ('blank', 'table', 'passage', 'exclude'):
            fixture = Fixture(); fixture.paragraph(fixture.body, 'question_stem')
            if boundary == 'table': fixture.table([['table_cell']])
            else: fixture.paragraph(fixture.body, boundary, action='blank' if boundary == 'blank' else 'exclude' if boundary == 'exclude' else 'replace')
            fixture.paragraph(fixture.body, 'diagram')
            self.assertEqual(apply_native_pagination(*fixture.args())['diagram_pairs'], [])
        fixture = Fixture(); stem = fixture.paragraph(fixture.body, 'question_stem')
        fixture.paragraph(fixture.body, 'diagram')
        ET.SubElement(ET.SubElement(stem, q('pPr')), q('pageBreakBefore'))
        self.assertEqual(apply_native_pagination(*fixture.args())['diagram_pairs'], [])

    def test_mixed_image_text_multiple_images_or_wrong_source_order_are_noop(self):
        for invalid in ('text', 'images', 'source_order'):
            fixture = Fixture(); fixture.paragraph(fixture.body, 'question_stem')
            diagram = fixture.paragraph(fixture.body, 'diagram')
            if invalid == 'text': ET.SubElement(ET.SubElement(diagram, q('r')), q('t')).text = 'source words'
            if invalid == 'images':
                ET.SubElement(ET.SubElement(ET.SubElement(diagram, q('r')), q('drawing')), '{' + NS['a'] + '}blip')
            if invalid == 'source_order': list(fixture.components.values())[-1]['source_order'] = 99
            self.assertEqual(apply_native_pagination(*fixture.args())['diagram_pairs'], [])


if __name__ == '__main__': unittest.main()
