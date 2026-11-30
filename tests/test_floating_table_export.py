"""Independent science-table fixture with merged cells and non-uniform columns."""
from io import BytesIO
from unittest import TestCase

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Twips

from services.draft_first.word_inplace.floating_tables import aligned_floating_tables


def science_sheet(anchors, *, separate=False, different=False):
    doc = Document()
    doc.sections[0].page_width = Twips(12000)
    for i, x in enumerate(anchors):
        if separate and i:
            doc.add_paragraph('下一组记录')
        widths = [1200, 2400, 3600] if x < 12000 else [1500, 3000, 4500]
        if different and x >= 12000:
            widths.reverse()
        table = doc.add_table(rows=4, cols=3)
        table.style = 'Table Grid'
        table.autofit = False
        for col, width in zip(table.columns, widths):
            col.width = Twips(width)
            for cell in col.cells:
                cell.width = Twips(width)
        table.cell(0, 0).merge(table.cell(0, 1)).text = '实验条件'
        table.cell(1, 2).text = '记录实验结果'
        pr = table._tbl.tblPr
        anchor = OxmlElement('w:tblpPr')
        anchor.set(qn('w:horzAnchor'), 'page')
        anchor.set(qn('w:tblpX'), str(x))
        pr.insert(0, anchor)
        total = pr.find(qn('w:tblW'))
        total.set(qn('w:type'), 'dxa')
        total.set(qn('w:w'), str(sum(widths)))
    result = BytesIO()
    doc.save(result)
    return result.getvalue()


class FloatingExport(TestCase):
    def test_recovers_off_page_segment_and_preserves_nonuniform_merged_cells(self):
        data = science_sheet([1200, 14500, 1200])
        fixed = aligned_floating_tables(data)
        self.assertNotEqual(fixed, data)
        tables = Document(BytesIO(fixed)).tables
        for table in tables:
            self.assertEqual([col.width.twips for col in table.columns], [1200, 2400, 3600])
            self.assertEqual(table.cell(0, 0).width.twips, 3600)
            self.assertEqual(table.cell(1, 2).text, '记录实验结果')
            self.assertEqual(table._tbl.tblPr.find(qn('w:tblpPr')).get(qn('w:tblpX')), '1200')
        self.assertEqual(aligned_floating_tables(fixed), fixed)

    def test_intended_offsets_separate_tables_and_ambiguous_groups_are_preserved(self):
        for data in (science_sheet([1200, 2500, 1200]), science_sheet([14500]),
                     science_sheet([1200, 14500], separate=True),
                     science_sheet([1200, 14500], different=True),
                     science_sheet([1200, 14500, 2000])):
            self.assertEqual(aligned_floating_tables(data), data)
