"""Regression tests for heading-count relaxation, blank-shell templates, and safe EQ fields."""
from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile

from docx import Document
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from lxml import etree as ET

from services.draft_first.word_inplace.preview_v2 import preview_inplace_word
from services.reference_layout.native_text import reject_unsafe_fields
from tools.replay_fault_fixtures import make_node, make_paper


def _grade4_spec():
    return {
        'title': '四年级语文单元测试卷',
        'grade': '四年级',
        'subject': '语文',
        'duration_minutes': 90,
    }


def _add_eq_field(paragraph, instr):
    for kind in ('begin', 'separate', 'end'):
        if kind == 'separate':
            run = paragraph.add_run()
            el = OxmlElement('w:instrText')
            el.set(qn('xml:space'), 'preserve')
            el.text = instr
            run._r.append(el)
        run = paragraph.add_run()
        fc = OxmlElement('w:fldChar')
        fc.set(qn('w:fldCharType'), kind)
        run._r.append(fc)


def _wps_style_template():
    doc = Document()
    doc.add_paragraph('某某学校四年级语文')
    doc.add_paragraph('阶段性练习')
    doc.add_paragraph('时量：90分钟    分值：100分')
    doc.add_paragraph('一、看拼音写词语。(10分)')
    doc.add_paragraph('旧题内容一')
    doc.add_paragraph('二、字词运用。(10分)')
    doc.add_paragraph('旧题内容二')
    doc.add_paragraph('三、句子练习。(10分)')
    p = doc.add_paragraph()
    _add_eq_field(p, r'eq \a\vs4\al\co1(1.)')
    p.add_run('保留的第三大题原句。')
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _blank_shell_template():
    doc = Document()
    doc.add_paragraph('某某学校四年级语文阶段性练习')
    doc.add_paragraph('班级：________  姓名：________  学号：________')
    doc.add_paragraph('时量：90分钟    分值：100分')
    doc.add_paragraph('')
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _two_section_five_question_content():
    nodes = [
        make_node('s1', 'section', None, 0, '一、结合语境，完成识字练习。'),
        make_node('q1', 'question', 's1', 0, '新题1。', number_label='1'),
        make_node('q2', 'question', 's1', 1, '新题2。', number_label='2'),
        make_node('s2', 'section', None, 1, '二、识字综合运用。'),
        make_node('q3', 'question', 's2', 0, '新题3。', number_label='3'),
        make_node('q4', 'question', 's2', 1, '新题4。', number_label='4'),
        make_node('q5', 'question', 's2', 2, '新题5。', number_label='5'),
    ]
    return make_paper('四年级语文单元测试卷', nodes)


class WordPreviewV2ShellAndEqTests(TestCase):
    def test_heading_template_with_more_draft_questions_and_eq_fields_succeeds(self):
        result = preview_inplace_word(_wps_style_template(), _two_section_five_question_content(), _grade4_spec())
        out = Document(BytesIO(result['docx']))
        text = '\n'.join(p.text for p in out.paragraphs)
        self.assertIn('一、结合语境，完成识字练习。', text)
        self.assertIn('5. 新题5。', text)
        self.assertNotIn('旧题内容一', text)
        self.assertNotIn('旧题内容二', text)
        self.assertIn('三、句子练习。(10分)', text)
        self.assertIn('保留的第三大题原句。', text)

    def test_blank_header_shell_template_inserts_questions_in_place(self):
        result = preview_inplace_word(_blank_shell_template(), _two_section_five_question_content(), _grade4_spec())
        out = Document(BytesIO(result['docx']))
        text = '\n'.join(p.text for p in out.paragraphs)
        self.assertIn('四年级语文单元测试卷', text)
        self.assertIn('班级：', text)
        self.assertIn('一、结合语境，完成识字练习。', text)
        self.assertIn('5. 新题5。', text)

    def test_reject_unsafe_fields_allows_eq_but_blocks_includetext_and_unbalanced(self):
        safe_xml = ET.fromstring(
            f'<w:body {nsdecls("w")}><w:p>'
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            r'<w:r><w:instrText>eq \x(① 修路)</w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
            '</w:p></w:body>'
        )
        reject_unsafe_fields(safe_xml)
        bad_xml = ET.fromstring(
            f'<w:body {nsdecls("w")}><w:p>'
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            '<w:r><w:instrText>INCLUDETEXT secret.docx</w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
            '</w:p></w:body>'
        )
        with self.assertRaises(ValueError):
            reject_unsafe_fields(bad_xml)
        unclosed = ET.fromstring(
            f'<w:body {nsdecls("w")}><w:p>'
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
            r'<w:r><w:instrText>eq \a(1.)</w:instrText></w:r>'
            '</w:p></w:body>'
        )
        with self.assertRaises(ValueError):
            reject_unsafe_fields(unclosed)

    def test_notice_numbers_are_not_mistaken_for_questions(self):
        from services.draft_first.word_inplace.preview_v2.markers import PreviewLayoutError, split_markers
        doc = Document()
        doc.add_paragraph('2026年校本素养测评')
        doc.add_paragraph('注意事项：1. 请用黑色签字笔作答；2. 卷面整洁。')
        doc.add_paragraph('【曲目一】写出旋律拍号。')
        with self.assertRaises(PreviewLayoutError):
            split_markers(doc.element.body, 5)
        doc2 = Document()
        doc2.add_paragraph('注意事项：')
        doc2.add_paragraph('1. 请填写姓名和班级。')
        doc2.add_paragraph('2. 字迹工整。')
        doc2.add_paragraph('一、识字与写字')
        doc2.add_paragraph('1. 看拼音写词语。')
        qs, hs = split_markers(doc2.element.body, 5)
        self.assertEqual(len(hs), 1)
        self.assertEqual(len(qs), 1)
        self.assertIn('看拼音写词语', ''.join(qs[0].itertext()))
