"""Regression for missing expected PDF characters despite extra output text."""
from io import BytesIO
import unittest

from docx import Document
from services.template_documents.source_conversion import docx_to_pdf

from services.workbench.reference_layout_pdf_check import verify_pdf_layout


class PdfLayoutVerificationTests(unittest.TestCase):
    def test_extra_actual_character_does_not_hide_missing_expected_character(self):
        source = BytesIO()
        document = Document()
        document.add_paragraph("AX")
        document.save(source)
        pdf = docx_to_pdf(source.getvalue())
        layout = [{"page": 1, "page_size_pt": {"width": 612, "height": 792},
            "elements": [{"role": "fixed", "type": "text", "bbox": {
                "x": 0, "y": 0, "width": 600, "height": 792}, "style": {}}]}]
        _, errors = verify_pdf_layout(pdf, layout, [["AB"]])
        self.assertTrue(any("缺少模板固定文字" in item.get("reason", "") for item in errors))


if __name__ == "__main__": unittest.main()
