from unittest import TestCase
from unittest.mock import patch
from services.draft_first.docx_helpers import pdf_from_docx
from services.template_documents.font_requirements import fallback_warnings, assert_render_fonts, MissingRenderFonts


class PdfFontFallbackTests(TestCase):
    def test_draft_pdf_allows_fallback_and_carries_warnings(self):
        warnings = []
        adapter = patch('services.draft_first.pdf_frame_spacing.pdf_frame_spacing', side_effect=lambda data:data)
        adapter.start()
        self.addCleanup(adapter.stop)
        with patch('services.template_documents.source_conversion.docx_to_pdf',
                   return_value=b'%PDF-test\n%%EOF') as convert:
            self.assertTrue(pdf_from_docx(b'word', font_warnings=warnings).startswith(b'%PDF'))
        convert.assert_called_once_with(b'word', exact_fonts=False, font_warnings=warnings)

    def test_missing_face_warns_and_explicit_strict_call_still_checks(self):
        with patch('services.template_documents.font_requirements.missing_render_fonts',
                   return_value=['宋体']):
            self.assertIn('宋体', fallback_warnings(b'word', {})[0])
            with self.assertRaises(MissingRenderFonts):
                assert_render_fonts(b'word', {})

    def test_conversion_integrity_failure_still_blocks(self):
        adapter = patch('services.draft_first.pdf_frame_spacing.pdf_frame_spacing', side_effect=lambda data:data)
        adapter.start()
        self.addCleanup(adapter.stop)
        with patch('services.template_documents.source_conversion.docx_to_pdf',return_value=b'broken'):
            with self.assertRaisesRegex(ValueError, '不完整'):
                pdf_from_docx(b'word')
