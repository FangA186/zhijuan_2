"""R2: new questions must inherit the source question's own local formatting per role."""
from io import BytesIO
from unittest import TestCase
from docx import Document
from docx.shared import Pt
from tests.word_inplace_fixtures import content, source_docx, spec
from services.draft_first.word_inplace import build_inplace_word


def saved(document):
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def find_paragraph(data, needle):
    for paragraph in Document(BytesIO(data)).paragraphs:
        if needle in paragraph.text:
            return paragraph
    raise AssertionError('未找到新题段落：' + needle)


class LocalFormat(TestCase):
    def setUp(self):
        self.source = source_docx()
        self.content = content()

    def test_direct_paragraph_and_run_format_is_inherited(self):
        document = Document(BytesIO(self.source))
        paragraph = document.paragraphs[5]
        paragraph.paragraph_format.left_indent = Pt(30)
        paragraph.paragraph_format.space_before = Pt(20)
        for run in paragraph.runs:
            run.font.size = Pt(18)
        result = build_inplace_word(saved(document), self.content, spec())
        paragraph = find_paragraph(result['docx'], '新题一')
        self.assertEqual(paragraph.paragraph_format.left_indent, Pt(30))
        self.assertEqual(paragraph.paragraph_format.space_before, Pt(20))
        self.assertEqual([run.font.size for run in paragraph.runs], [Pt(18)])
        self.assertEqual(result['quality']['status'], 'REVIEW')

    def test_two_questions_keep_their_own_formats(self):
        document = Document(BytesIO(self.source))
        first = document.paragraphs[5]
        first.paragraph_format.left_indent = Pt(30)
        for run in first.runs:
            run.font.size = Pt(18)
        second = document.paragraphs[7]
        second.paragraph_format.left_indent = Pt(45)
        for run in second.runs:
            run.font.size = Pt(12)
        result = build_inplace_word(saved(document), self.content, spec())
        one = find_paragraph(result['docx'], '新题一')
        two = find_paragraph(result['docx'], '新题二')
        self.assertEqual(one.paragraph_format.left_indent, Pt(30))
        self.assertEqual(two.paragraph_format.left_indent, Pt(45))
        self.assertEqual([run.font.size for run in one.runs], [Pt(18)])
        self.assertEqual([run.font.size for run in two.runs], [Pt(12)])

    def test_source_paragraph_style_reference_is_kept(self):
        document = Document(BytesIO(self.source))
        document.paragraphs[5].style = 'Quote'
        result = build_inplace_word(saved(document), self.content, spec())
        paragraph = find_paragraph(result['docx'], '新题一')
        self.assertEqual(paragraph.style.name, 'Quote')
        two = find_paragraph(result['docx'], '新题二')
        self.assertNotEqual(two.style.name, 'Quote')

    def test_user_explicit_format_wins_over_source_prototype(self):
        document = Document(BytesIO(self.source))
        paragraph = document.paragraphs[5]
        paragraph.paragraph_format.left_indent = Pt(30)
        for run in paragraph.runs:
            run.font.size = Pt(18)
        current = content()
        current['nodes'][1]['format'] = {'font_size_pt': 12, 'space_before_pt': 4}
        result = build_inplace_word(saved(document), current, spec())
        paragraph = find_paragraph(result['docx'], '新题一')
        self.assertEqual([run.font.size for run in paragraph.runs], [Pt(12)])
        self.assertEqual(paragraph.paragraph_format.space_before, Pt(4))

    def test_numbering_is_not_duplicated(self):
        result = build_inplace_word(self.source, self.content, spec())
        paragraph = find_paragraph(result['docx'], '新题一')
        self.assertFalse(paragraph._p.xpath('./w:pPr/w:numPr'))
        self.assertEqual(paragraph.text.count('1. '), 1)
        self.assertTrue(paragraph.text.startswith('1. 新题一'))
        self.assertNotIn('1．', paragraph.text)

    def test_answer_space_height_is_not_compressed(self):
        result = build_inplace_word(self.source, self.content, spec())
        document = Document(BytesIO(result['docx']))
        rows = [item for item in document.paragraphs if not item.text and item.paragraph_format.line_spacing]
        answer_rows = [item for item in rows if item.paragraph_format.line_spacing == Pt(18)]
        self.assertGreaterEqual(len(answer_rows), 4)
