"""Reading roles, template answer rules and writing-grid binding."""
from io import BytesIO
from unittest import TestCase

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

from services.draft_first.word_inplace.preview_v2 import preview_inplace_word


def _source():
    document = Document()
    document.add_paragraph('2026年秋季学期九月份大作业设计')
    document.add_paragraph('五年级语文')
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = '作业内容'
    table.cell(0, 1).text = '第一单元'
    document.add_paragraph('一、积累与运用（20分）')
    document.add_paragraph('（一）课内阅读，完成1～2题（10分）')
    title = document.add_paragraph('春日')
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    body = document.add_paragraph('春天来了，草地绿了，花儿开了，小鸟在树上唱歌，孩子们在草地上奔跑。')
    body.paragraph_format.first_line_indent = Pt(24)
    document.add_paragraph('1.短文写了哪些景物？（2分）')
    rule = document.add_paragraph('________________________________')
    rule.paragraph_format.line_spacing = Pt(18)
    document.add_paragraph('')
    document.add_paragraph('二、习作（20分）')
    document.add_paragraph('2.题目：写一处景物')
    document.add_table(rows=20, cols=20)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _node(node_id, kind, parent_id, order, text, label=None):
    return {'node_id': node_id, 'kind': kind, 'parent_id': parent_id, 'order': order,
            'number_label': label, 'text': text, 'asset': None, 'source_refs': []}


def _content():
    nodes = [
        _node('sec1', 'section', None, 0, '一、积累与运用（20分）'),
        _node('sm1', 'shared_material', 'sec1', 0, '（一）课内阅读（10分）\n春日\n春天来了，草地绿了，花儿开了。'),
        _node('q1', 'question', 'sm1', 0, '短文写了哪些景物？', '1'),
        _node('q1_as', 'answer_space', 'q1', 0, '____\n____'),
        _node('sec2', 'section', None, 1, '二、习作（20分）'),
        _node('q2', 'question', 'sec2', 0, '题目：写一处景物\n要求：不少于300字。', '2'),
        _node('q2_as', 'answer_space', 'q2', 0, '\n'.join(['____'] * 12)),
    ]
    return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 1,
            'title': '小学三年级上册语文第五、六单元测试卷', 'status': 'EDITABLE_DRAFT',
            'completeness_issues': [], 'nodes': nodes}


def _spec():
    return {'title': _content()['title'], 'curriculum_selection': {'textbooks': [{'dims': {
        'zxxnj': {'name': '三年级'}, 'zxxxk': {'name': '语文'}}}]}}


class ReadingRoleTests(TestCase):
    def setUp(self):
        self.result = preview_inplace_word(_source(), _content(), _spec())
        self.document = Document(BytesIO(self.result['docx']))
        self.texts = [paragraph.text for paragraph in self.document.paragraphs]

    def test_article_title_is_centred_and_body_has_first_line_indent(self):
        title = next(p for p in self.document.paragraphs if p.text == '春日')
        self.assertEqual(title.alignment.name, 'CENTER')
        body = next(p for p in self.document.paragraphs if p.text.startswith('春天来了'))
        self.assertIsNotNone(body.paragraph_format.first_line_indent)

    def test_template_rule_lines_are_reused_for_short_answer(self):
        from docx.oxml.ns import qn
        rules = [paragraph for paragraph in self.document.paragraphs
                 if paragraph._p.xpath('./w:pPr/w:tabs/w:tab[@w:leader="underscore"]')]
        self.assertGreaterEqual(len(rules), 3)
        self.assertFalse(any(text.startswith('___') for text in self.texts))

    def test_long_writing_space_is_bound_to_template_grid_once(self):
        self.assertIn('q2_as', self.result['quality']['writing_grid_bound'])
        start = next(index for index, text in enumerate(self.texts) if '题目：写一处景物' in text)
        blanks = [text for text in self.texts[start:] if not text.strip()]
        self.assertLess(len(blanks), 3)
        from docx.oxml.ns import qn
        marks = [bookmark.get(qn('w:name')) for table in self.document.element.body.iter(qn('w:tbl'))
                 for bookmark in table.iter(qn('w:bookmarkStart'))]
        self.assertTrue(any(name for name in marks))
