"""One observed PDF line must not become two overlaid preview elements."""
import io
import unittest
from unittest.mock import patch

from docx import Document
from pypdf import PdfWriter
from services.reference_layout.extract import extract_reference_layout


class DocxLayoutDedupTests(unittest.TestCase):
    def extract(self, paragraphs, lines):
        document = Document()
        for text in paragraphs:
            document.add_paragraph(text)
        docx = io.BytesIO()
        document.save(docx)
        pdf = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=600, height=800)
        writer.write(pdf)
        pages = [{"width": 600, "height": 800, "lines": [
            {"text": text, "bbox": [20, 20 + i * 20, 500, 40 + i * 20]}
            for i, text in enumerate(lines)]}]
        with patch('services.reference_layout.extract.extract_pdf_bbox', return_value=(pages, None)):
            return extract_reference_layout('test.docx', '', docx.getvalue(), rendered_pdf=pdf.getvalue())

    def test_located_node_reuses_line_and_retains_both_source_ids(self):
        result = self.extract(['1. 题干文字'], ['1. 题干文字'])
        elements = result['pages'][0]['elements']
        self.assertEqual(len(elements), 1)
        self.assertEqual(elements[0]['text'], '1. 题干文字')
        self.assertEqual(elements[0]['source_ids'], ['pdf-1-line-1', result['blocks'][0]['source_id']])
        self.assertEqual(result['blocks'][0]['bbox'], elements[0]['bbox'])
        self.assertEqual(elements[0]['role'], 'unknown')

    def test_ambiguous_and_wrapped_text_remain_unlocated_with_one_issue(self):
        result = self.extract(['重复文字', '跨行段落'], ['重复文字', '重复文字', '跨行', '段落'])
        self.assertEqual(len(result['pages'][0]['elements']), 4)
        self.assertTrue(all('bbox' not in block for block in result['blocks']))
        issues = [issue for issue in result['reliability']['issues'] if issue['code'] == 'DOCX_BLOCK_UNLOCATED']
        self.assertEqual(len(issues), 1)
        self.assertIn('2 个', issues[0]['detail'])
        self.assertNotIn('流式补充', issues[0]['detail'])


if __name__ == '__main__':
    unittest.main()
