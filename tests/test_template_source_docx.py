"""OOXML reading order survives corrupt PDF glyph-run ordering."""
import io
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from services.template_documents.source_docx import docx_segments


def make_docx(body):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        archive.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/'
            'wordprocessingml/2006/main"><w:body>' + body + '</w:body></w:document>')
    return output.getvalue()


class DocxSourceTests(unittest.TestCase):
    def parse(self, data, extracted='unrelated rendered text'):
        pages = [SimpleNamespace(extract_text=lambda: extracted)]
        with patch('services.template_documents.source_docx.PdfReader', return_value=SimpleNamespace(pages=pages)):
            return docx_segments(data, b'pdf', {'asset_id': 'original'}, {'asset_id': 'preview'},
                                 [], [], 'template', None, 'file', 999999999)[0]

    def test_mixed_font_runs_keep_ooxml_order_instead_of_broken_pdf_order(self):
        data = make_docx('<w:p><w:r><w:t>本次活动的口号是</w:t></w:r>'
                         '<w:r><w:t>发现家乡美景</w:t></w:r></w:p>')
        rows = self.parse(data, '本次活的口号是发现家乡美景动')
        self.assertEqual(rows[0]['text'], '本次活动的口号是发现家乡美景')
        self.assertIsNone(rows[0]['page'])

    def test_nested_textbox_paragraph_is_not_duplicated(self):
        data = make_docx('<w:p><w:r><w:t>标题</w:t></w:r><w:p><w:r><w:t>密封线</w:t>'
                         '</w:r></w:p></w:p>')
        self.assertEqual([row['text'] for row in self.parse(data)], ['标题', '密封线'])

    def test_tabs_and_breaks_preserve_text_boundaries(self):
        data = make_docx('<w:p><w:r><w:t>hello</w:t><w:tab/><w:t>world</w:t><w:br/>'
                         '<w:t>next</w:t></w:r></w:p>')
        self.assertEqual(self.parse(data)[0]['text'], 'hello\tworld\nnext')


if __name__ == '__main__':
    unittest.main()
