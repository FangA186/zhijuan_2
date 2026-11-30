import io
import unittest
from docx import Document
from services.requirements.extract import docx_text, pdf_text


class RequirementsExtractTests(unittest.TestCase):
    def test_docx_keeps_body_tables_and_header(self):
        document = Document()
        document.add_paragraph('考查范围：第四单元除外')
        table = document.add_table(rows=1, cols=1)
        table.cell(0, 0).text = '默写八分'
        document.add_paragraph('整体偏简单')
        document.sections[0].header.paragraphs[0].text = '补充要求'
        data = io.BytesIO()
        document.save(data)
        self.assertEqual(docx_text(data.getvalue()), '考查范围：第四单元除外\n默写八分\n整体偏简单\n补充要求')

    def test_pdf_without_readable_page_is_not_silently_skipped(self):
        from pypdf import PdfWriter
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        data = io.BytesIO()
        writer.write(data)
        with self.assertRaisesRegex(ValueError, '无法读取'):
            pdf_text(data.getvalue())
