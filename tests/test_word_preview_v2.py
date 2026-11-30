"""Template-preserving preview: structure mismatch keeps the source frame and styles."""
from io import BytesIO
from unittest import TestCase

from docx import Document
from docx.shared import Pt

from services.draft_first.word_inplace.preview_v2 import preview_inplace_word


def source_docx():
    document = Document()
    document.add_paragraph('2026年秋季学期九月份大作业设计')
    document.add_paragraph('五年级语文')
    document.add_paragraph('班级：                  学号：              姓名：')
    table = document.add_table(rows=2, cols=4)
    table.cell(0, 0).text = '作业内容'
    table.cell(0, 1).text = '第一单元、第二单元第8课'
    table.cell(0, 2).text = '题号'
    table.cell(1, 0).text = '得分'
    document.add_paragraph('一、积累与运用（36分）')
    document.add_paragraph('1.旧题一（2分）')
    document.add_paragraph('2.旧题二（2分）')
    document.add_paragraph('二、阅读理解（34分）')
    document.add_paragraph('3.旧题三（2分）')
    document.add_paragraph('4.旧题四（2分）')
    document.add_paragraph('________________________________三、交流与表达（30分）')
    document.add_paragraph('5.旧作文题')
    empty = document.add_table(rows=2, cols=2)
    empty.cell(0, 0).text = ''
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def node(node_id, kind, parent_id, order, text, label=None):
    return {'node_id': node_id, 'kind': kind, 'parent_id': parent_id, 'order': order,
            'number_label': label, 'text': text, 'asset': None, 'source_refs': []}


def content():
    nodes = [
        node('sec1', 'section', None, 0, '积累与运用（47分）\n学校观察营开营啦。'),
        node('q1', 'question', 'sec1', 0, '新题一：请写出观察记录。', '1'),
        node('q1_a', 'answer_space', 'q1', 0, '观察记录：\n________________'),
        node('q2', 'question', 'sec1', 1, '新题二：选择正确选项。', '2'),
        node('sec2', 'section', None, 1, '阅读理解（28分）\n请阅读材料后作答。'),
        node('q3', 'question', 'sec2', 0, '新题三：概括人物心理。', '3'),
        node('q3_a', 'answer_space', 'q3', 0, '答：\n________________'),
        node('q4', 'question', 'sec2', 1, '新题四：复制句子并改写。', '4'),
        node('sec3', 'section', None, 2, '习作（25分）\n请任选一个任务完成习作。'),
        node('q5', 'question', 'sec3', 0, '新题五：完成任务一并写清经过。', '5'),
    ]
    return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 1,
            'title': '小学三年级上册语文第五、六单元测试卷', 'status': 'EDITABLE_DRAFT',
            'completeness_issues': [], 'nodes': nodes}


def spec():
    return {'title': content()['title'], 'curriculum_selection': {'textbooks': [{'dims': {
        'zxxnj': {'name': '三年级'}, 'zxxxk': {'name': '语文'}}}]}}


class PreviewTemplateTests(TestCase):
    def test_structure_mismatch_keeps_frame_and_heading_styles(self):
        result = preview_inplace_word(source_docx(), content(), spec())
        document = Document(BytesIO(result['docx']))
        text = '\n'.join(paragraph.text for paragraph in document.paragraphs)
        self.assertIn('小学三年级上册语文第五、六单元测试卷', text)
        self.assertIn('三年级语文', text)
        self.assertIn('一、积累与运用（47分）', text)
        self.assertIn('二、阅读理解（28分）', text)
        self.assertIn('三、习作（25分）', text)
        self.assertIn('1. 新题一', text)
        self.assertIn('5. 新题五', text)
        self.assertNotIn('旧题一', text)
        self.assertNotIn('旧作文题', text)
        table_text = '\n'.join(cell.text for row in document.tables[0].rows for cell in row.cells)
        self.assertIn('第五单元、第六单元', table_text)
        self.assertEqual(len(document.tables), 2)
        self.assertEqual(result['quality']['frame_tables'], 1)

    def test_unsafe_frame_text_is_rejected_not_previewed(self):
        document = Document(BytesIO(source_docx()))
        document.paragraphs[0].insert_paragraph_before('速查：1.A 2.B 3.C')
        buffer = BytesIO()
        document.save(buffer)
        with self.assertRaises(ValueError):
            preview_inplace_word(buffer.getvalue(), content(), spec())

    def test_formal_word_only_falls_back_to_template_preview(self):
        from services.draft_first.layout_word_only import _preview_fallback
        from services.draft_first.word_inplace.preview_v2 import RENDERER
        built, mode = _preview_fallback(source_docx(), {'content': content(), 'spec': spec(),
                                                        'scoring': None, 'assets': {}}, None)
        self.assertEqual(mode, 'word_inplace_v2')
        self.assertEqual(built['artifact']['renderer'], RENDERER)
        self.assertTrue(built['docx'][:2] == b'PK')

    def test_no_question_markers_is_rejected(self):
        source = source_docx()
        document = Document(BytesIO(source))
        for paragraph in list(document.paragraphs):
            paragraph.text = '没有题号'
        buffer = BytesIO()
        document.save(buffer)
        with self.assertRaises(ValueError):
            preview_inplace_word(buffer.getvalue(), content(), spec())
