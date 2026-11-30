"""Template role styles: regular weight inherited, option rows kept, lead-in not added."""
from io import BytesIO
from unittest import TestCase

from docx import Document
from docx.shared import Pt

from services.draft_first.word_inplace.preview_v2 import preview_inplace_word


def _source():
    document = Document()
    document.add_paragraph('2026年秋季学期九月份大作业设计')
    document.add_paragraph('五年级语文')
    document.add_paragraph('班级：            学号：              姓名：')
    table = document.add_table(rows=3, cols=4)
    table.cell(0, 0).text = '作业内容'
    table.cell(0, 1).text = '第一单元、第二单元第8课'
    table.cell(0, 2).text = '题号'
    table.cell(0, 3).text = '一'
    table.cell(1, 0).text = '得分'
    table.cell(2, 0).text = '批改人'
    document.add_paragraph('一、积累与运用（36分）')
    instruction = document.add_paragraph('请把答案写在答题卡上。')
    instruction.runs[0].bold = True
    stem = document.add_paragraph()
    stem.add_run('1.旧题一（2分）')
    stem.paragraph_format.line_spacing = Pt(20)
    stem.paragraph_format.first_line_indent = Pt(24)
    for run in stem.runs:
        run.bold = False
    document.add_paragraph('A．旧选项甲　　B．旧选项乙')
    document.add_paragraph('C．旧选项丙　　D．旧选项丁')
    stem2 = document.add_paragraph()
    stem2.add_run('2.旧题二（2分）')
    for run in stem2.runs:
        run.bold = False
    document.add_paragraph('A．旧选项一')
    document.add_paragraph('B．旧选项二')
    document.add_paragraph('C．旧选项三')
    document.add_paragraph('D．旧选项四')
    paragraph = document.add_paragraph('旧题二续段材料，按模板正文样式排。')
    paragraph.paragraph_format.first_line_indent = Pt(24)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _node(node_id, kind, parent_id, order, text, label=None):
    return {'node_id': node_id, 'kind': kind, 'parent_id': parent_id, 'order': order,
            'number_label': label, 'text': text, 'asset': None, 'source_refs': []}


def _content():
    nodes = [
        _node('sec1', 'section', None, 0, '积累与运用（47分）'),
        _node('q1', 'question', 'sec1', 0, '积累题：请选出正确的一项。\n续段：材料内容', '1'),
        _node('q1_a', 'option', 'q1', 0, '甲', 'A'),
        _node('q1_b', 'option', 'q1', 1, '乙', 'B'),
        _node('q1_c', 'option', 'q1', 2, '丙', 'C'),
        _node('q1_d', 'option', 'q1', 3, '丁', 'D'),
        _node('q2', 'question', 'sec1', 1, '选择题：请选出正确的一项。', '2'),
        _node('q2_a', 'option', 'q2', 0, '一', 'A'),
        _node('q2_b', 'option', 'q2', 1, '二', 'B'),
        _node('q2_c', 'option', 'q2', 2, '三', 'C'),
        _node('q2_d', 'option', 'q2', 3, '四', 'D'),
    ]
    return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 1,
            'title': '小学三年级上册语文第五、六单元测试卷', 'status': 'EDITABLE_DRAFT',
            'completeness_issues': [], 'nodes': nodes}


def _spec():
    return {'title': _content()['title'], 'curriculum_selection': {'textbooks': [{'dims': {
        'zxxnj': {'name': '三年级'}, 'zxxxk': {'name': '语文'}}}]}}


class PreviewStyleTests(TestCase):
    def setUp(self):
        self.result = preview_inplace_word(_source(), _content(), _spec())
        self.document = Document(BytesIO(self.result['docx']))
        self.texts = [paragraph.text for paragraph in self.document.paragraphs]

    def test_section_heading_is_followed_by_template_instruction_then_first_question(self):
        heading = self.texts.index('一、积累与运用（47分）')
        self.assertEqual(self.texts[heading + 1], '请把答案写在答题卡上。')
        remaining = [text for text in self.texts[heading + 2:] if text.strip()]
        self.assertTrue(remaining[0].startswith('1. 积累题'))
        self.assertNotIn('温馨提示', '\n'.join(self.texts))

    def test_template_instruction_is_kept_after_heading(self):
        self.assertIn('请把答案写在答题卡上。', self.texts)
        position = self.texts.index('请把答案写在答题卡上。')
        self.assertEqual(self.texts[position - 1], '一、积累与运用（47分）')
        remaining = [text for text in self.texts[position + 1:] if text.strip()]
        self.assertTrue(remaining[0].startswith('1. 积累题'))
        kept = next(paragraph for paragraph in self.document.paragraphs
                    if paragraph.text == '请把答案写在答题卡上。')
        self.assertTrue(all(run.bold in (True, None) and run.bold is not False
                            for run in kept.runs))

    def test_template_regular_weight_replaces_renderer_bold(self):
        from zipfile import ZipFile
        from lxml import etree as ET
        W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        root = ET.fromstring(ZipFile(BytesIO(self.result['docx'])).read('word/document.xml'))
        stem = next(paragraph for paragraph in root.iter(W + 'p')
                    if ''.join(node.text or '' for node in paragraph.iter(W + 't')).startswith('1. 积累题'))
        for run in stem.findall(W + 'r'):
            bold = run.find(W + 'rPr/' + W + 'b')
            self.assertIsNotNone(bold)
            self.assertEqual(bold.get(W + 'val'), '0')

    def test_continuation_line_gets_its_own_paragraph_and_indent(self):
        self.assertIn('续段：材料内容', self.texts)
        position = self.texts.index('续段：材料内容')
        self.assertTrue(self.texts[position - 1].startswith('1. 积累题'))
        self.assertIsNotNone(self.document.paragraphs[position].paragraph_format.first_line_indent)

    def test_short_options_keep_source_same_row_layout(self):
        tables = [table for table in self.document.tables
                  if table.cell(0, 0).text.strip().startswith('A.')]
        self.assertTrue(tables, '同一行选项应生成选项表格')
        table = tables[0]
        self.assertEqual(len(table.columns), 2)
        self.assertEqual([cell.text for cell in table.rows[0].cells], ['A. 甲', 'B. 乙'])

    def test_source_vertical_options_stay_one_per_line(self):
        q2_texts = [text for text in self.texts if text.strip() in ('A. 一', 'B. 二', 'C. 三', 'D. 四')]
        self.assertEqual(q2_texts, ['A. 一', 'B. 二', 'C. 三', 'D. 四'])
