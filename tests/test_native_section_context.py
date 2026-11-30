"""Only exact section names plus full finite scoring language are trusted headers."""
from io import BytesIO
import unittest
from docx import Document
from services.workbench.native_section_context import source_section_part
from services.workbench.native_prelude_facts import source_prelude_parts


class SourceSectionContextTests(unittest.TestCase):
    def test_two_real_shape_captions_match_their_confirmed_name_and_number(self):
        first = '一、选择题（本大题包括15小题，每题3分，共45分）'
        second = '二、非选择题：本大题共6小题，第16题7分，第17题8分，第18\u00ad\u00ad21题各10分，每空1分，文字或符号表达式2分；共55分'
        self.assertTrue(source_section_part(first, '一、选择题'))
        self.assertTrue(source_section_part(second, '二、非选择题'))
        self.assertFalse(source_section_part(first, '二、选择题'))
        self.assertFalse(source_section_part(second, '一、非选择题'))

    def test_question_answer_private_or_extra_prose_is_never_a_section_header(self):
        for suffix in ['，计算溶液质量', '：答案是A', '，姓名：小明', '，本题请选择正确叙述',
                       '（本大题共6小题，解析如下）', '（第16题正确答案7分）']:
            self.assertFalse(source_section_part('一、选择题' + suffix, '一、选择题'))
        self.assertFalse(source_section_part('（1）选择题（共45分）', '一、选择题'))
        self.assertFalse(source_section_part('一、非选择题（共55分）', '一、选择题'))

    def test_all_sections_scan_past_questions_but_other_metadata_does_not(self):
        document = Document()
        for text in ['源标题', '一、选择题（本大题包括15小题，每题3分，共45分）',
                     '1．question', '2025-2026学年度第一学期',
                     '二、非选择题：本大题共6小题，第16题7分，共55分', '16．question']:
            document.add_paragraph(text)
        out = BytesIO(); document.save(out)
        structure = {'header': {'title': '源标题'}, 'sections': [
            {'id': 'first', 'title': '一、选择题'}, {'id': 'second', 'title': '二、非选择题'}]}
        proof = source_prelude_parts(out.getvalue(), structure)
        self.assertEqual([p['selector'] for p in proof],
            ['context/title', 'context/section/first/title', 'context/section/second/title'])
        self.assertFalse(any(p['selector'] == 'context/academic_term' for p in proof))
