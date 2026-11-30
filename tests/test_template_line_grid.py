"""Grid-backed generated text has explicit, non-clipping line height."""
from unittest import TestCase
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from services.draft_first.template_line_grid import explicit_grid_spacing


class TemplateLineGrid(TestCase):
    def sample(self):
        document = Document()
        grid = document.sections[0]._sectPr.find(qn('w:docGrid'))
        grid.set(qn('w:type'), 'lines')
        grid.set(qn('w:linePitch'), '312')
        paragraph = document.add_paragraph('English and 中文')
        paragraph.runs[0].font.size = Pt(12)
        return document, paragraph

    def test_implicit_grid_becomes_same_explicit_line_height(self):
        document, paragraph = self.sample()
        explicit_grid_spacing(document, paragraph)
        self.assertAlmostEqual(paragraph.paragraph_format.line_spacing.pt, 15.6)
        self.assertEqual(paragraph._p.pPr.find(qn('w:snapToGrid')).get(qn('w:val')), '0')
        self.assertEqual(paragraph.text, 'English and 中文')

    def test_explicit_spacing_and_large_text(self):
        document, paragraph = self.sample()
        paragraph.paragraph_format.line_spacing = Pt(22)
        explicit_grid_spacing(document, paragraph)
        self.assertEqual(paragraph.paragraph_format.line_spacing.pt, 22)
        paragraph.paragraph_format.line_spacing = None
        paragraph.runs[0].font.size = Pt(24)
        explicit_grid_spacing(document, paragraph)
        self.assertAlmostEqual(paragraph.paragraph_format.line_spacing.pt, 31.2)

    def test_images_and_missing_grid_keep_automatic_height(self):
        document, paragraph = self.sample()
        paragraph.runs[0]._r.append(OxmlElement('w:drawing'))
        explicit_grid_spacing(document, paragraph)
        self.assertIsNone(paragraph.paragraph_format.line_spacing)
        document, paragraph = self.sample()
        section = document.sections[0]._sectPr
        section.remove(section.find(qn('w:docGrid')))
        explicit_grid_spacing(document, paragraph)
        self.assertIsNone(paragraph.paragraph_format.line_spacing)
