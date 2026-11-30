import unittest
from io import BytesIO
from docx import Document
from services.draft_first.docx_helpers import bookmarked_paragraph,as_bytes
from services.draft_first.text_tables import text_blocks

class TextTableTests(unittest.TestCase):
    def test_native_table_keeps_cells_and_anchor(self):
        d=Document();bookmarked_paragraph(d,{'node_id':'q17'},'完成表格\n| 时间 | 表现 |\n| --- | --- |\n| 小时候 | （1）____ |\n| 后来 | __ |',bold=True)
        got=Document(BytesIO(as_bytes(d)));self.assertEqual(len(got.tables),1)
        self.assertEqual(got.tables[0].cell(1,1).text,'（1）____')
        self.assertEqual(len(got._element.xpath('//w:bookmarkStart')),1)
    def test_malformed_kept_as_text_and_escaped_pipe_retained(self):
        self.assertEqual(text_blocks('| A | B |\n| C |')[0][0],'text')
        self.assertEqual(text_blocks('| A | B |\n| x\\|y | z |')[0][1][1][0],'x|y')

    def test_word_bank_without_header_keeps_all_items_same_weight(self):
        d=Document();bookmarked_paragraph(d,{'node_id':'bank'},'| take part in | look forward to |\n| make use of | come up with |')
        self.assertFalse(any(r.bold for row in d.tables[0].rows for cell in row.cells for p in cell.paragraphs for r in p.runs))
        self.assertFalse(d.tables[0]._tbl.xpath('.//w:tblHeader'))
