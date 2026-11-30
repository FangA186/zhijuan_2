from unittest import TestCase
from docx import Document
from services.draft_first.docx_helpers import as_bytes, bookmarked_paragraph
from services.draft_first.word_quality import assert_word_output
from services.draft_first.template_quality import check_template_output
from tests.test_template_pdf_reading_order import page_pdf
from unittest.mock import patch


class ScoredMultilineIntegrity(TestCase):
    node = {'kind': 'question', 'node_id': 'item', 'number_label': '1',
            'text': '解释（2分）的含义。\n第一段。\n第二段。'}
    content = {'title': '标题', 'nodes': [node]}
    scoring = {'items': [{'kind': 'question', 'points_x100': 650, 'status': 'KNOWN',
                          'owner_node_ids': ['item']}]}
    stem = '解释（2分）的含义。'
    tail = '\n第一段。\n第二段。'

    def file(self, text):
        doc = Document()
        doc.add_paragraph('标题')
        bookmarked_paragraph(doc, self.node, text)
        return as_bytes(doc)

    def test_head_tail_and_unscored_content(self):
        for body, scoring in [(self.stem + '（6.5分）', self.scoring),
                              ('（6.5分）' + self.stem, self.scoring), (self.stem, None)]:
            docx = self.file('1. ' + body + self.tail)
            assert_word_output(docx, docx, self.content, scoring=scoring)

    def test_incorrect_score_deleted_or_reordered_text_still_fails(self):
        valid = '1. ' + self.stem + '（6.5分）' + self.tail
        for bad in (valid.replace('6.5分', '5分'), valid.replace('第一段。', ''),
                    valid.replace(self.tail, '\n第二段。\n第一段。'), valid.replace('（2分）', '')):
            docx = self.file(bad)
            with self.assertRaisesRegex(ValueError, 'item'):
                assert_word_output(docx, docx, self.content, scoring=self.scoring)

    def test_pdf_requires_same_score_and_order_as_word(self):
        from services.draft_first.template_quality import normalized
        text = '1. ' + self.stem + '（6.5分）' + self.tail
        docx = self.file(text)
        pdf = page_pdf()
        for visible in (text, text.replace('（6.5分）', ''), text.replace('第一段。', ''),
                        text.replace(self.tail, '\n第二段。\n第一段。')):
            with patch('services.draft_first.template_quality.pdf_body_text',
                       return_value=normalized('标题' + visible)):
                checks = check_template_output(docx, docx, self.content, pdf, pdf, scoring=self.scoring)
            self.assertEqual(checks['missing_word_nodes'], [])
            self.assertEqual(checks['missing_pdf_nodes'], [] if visible == text else ['item'])
