"""OCR text does not certify preservation of physical geometry or answer separation."""
import unittest
from services.template_documents.source_review import add_visual_review, has_complex_docx_layout, visual_source
from tests.test_template_source_docx import make_docx


class VisualReviewTests(unittest.TestCase):
    def test_page_image_is_private_and_blocks_confirmation_until_teacher_classifies_it(self):
        source = visual_source('pdf', 2, 'page-image', 'file')
        original = {'document': {'source_handling': [], 'unresolved': []}, 'answers': [], 'unclassified': []}
        result = add_visual_review(original, [source])
        private = result['unclassified'][0]
        self.assertEqual(private['asset_id'], 'page-image')
        self.assertEqual(private['source_anchor']['page'], 2)
        self.assertEqual(result['document']['source_handling'][0]['disposition'], 'unclassified')
        self.assertFalse(result['document']['source_handling'][0]['teacher_acknowledged'])
        self.assertEqual(result['document']['unresolved'][0]['source_ids'], [source['source_id']])
        self.assertFalse(original['unclassified'])
        with self.assertRaisesRegex(ValueError, 'AI不得提前分类'):
            add_visual_review(result, [source])

    def test_physical_table_or_equation_needs_visual_review_even_when_text_extraction_succeeds(self):
        self.assertFalse(has_complex_docx_layout(make_docx('<w:p><w:r><w:t>普通正文</w:t></w:r></w:p>')))
        self.assertTrue(has_complex_docx_layout(make_docx('<w:tbl><w:tr><w:tc><w:p/></w:tc></w:tr></w:tbl>')))
        self.assertTrue(has_complex_docx_layout(make_docx('<w:p><m:oMath xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"/></w:p>')))


if __name__ == '__main__':
    unittest.main()
