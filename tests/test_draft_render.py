"""Offline render smoke: student/answer-sheet/teacher DOCX+PDF, no fake score."""
import unittest
from docx import Document
from io import BytesIO

from services.draft_first.docx_helpers import pdf_from_docx, assert_docx
from services.draft_first.render_student import student_docx, answer_sheet_docx
from services.draft_first.render_teacher import teacher_answers_docx


def content(status='EDITABLE_DRAFT'):
    return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 1, 'title': '测试初稿',
            'status': status, 'completeness_issues': [],
            'nodes': [
                {'node_id': 's1', 'kind': 'section', 'parent_id': None, 'order': 0,
                 'number_label': None, 'text': '第一大题', 'asset': None, 'source_refs': []},
                {'node_id': 'q1', 'kind': 'question', 'parent_id': 's1', 'order': 0,
                 'number_label': '1', 'text': '下列选项正确的是？', 'asset': None, 'source_refs': []},
                {'node_id': 'o1', 'kind': 'option', 'parent_id': 'q1', 'order': 0,
                 'number_label': None, 'text': 'A. 选项一', 'asset': None, 'source_refs': []},
                {'node_id': 'o2', 'kind': 'option', 'parent_id': 'q1', 'order': 1,
                 'number_label': None, 'text': 'B. 选项二', 'asset': None, 'source_refs': []},
                {'node_id': 'a1', 'kind': 'answer_space', 'parent_id': 'q1', 'order': 2,
                 'number_label': None, 'text': '', 'asset': None, 'source_refs': []},
            ]}


def scoring(revision=1):
    return {'schema_version': 1, 'revision': revision, 'content_revision': 1,
            'status': 'PROPOSED', 'target_total_score_x100': 200, 'source_declared_total_score_x100': None,
            'items': [
                {'item_id': 'i1', 'kind': 'question', 'owner_node_ids': ['q1'],
                 'points_x100': 200, 'contributes_to_maximum': True, 'included_in_item_id': None,
                 'source_evidence': [], 'status': 'KNOWN'},
            ]}


class DraftRenderTests(unittest.TestCase):
    def test_student_docx_and_pdf_omit_fake_score(self):
        # Use an explicitly installed fixture font; source-font absence has its own negative tests.
        typography = {role: {'family':'Songti SC','size_pt':11,'bold':False}
                      for role in ('body','title','heading','metadata','footer','material')}
        data = student_docx(content(), {'layout_preferences': {'paper_size': 'A4', 'columns': 1, 'typography':typography},
            'duration_minutes': 60, 'purpose': 'formal'}, None, {}, None, confirmed=False)
        assert_docx(data)
        self.assertNotIn(b'0\xe5\x88\x86', data)
        pdf = pdf_from_docx(data)
        self.assertTrue(pdf.startswith(b'%PDF-'))

    def test_confirmed_student_shows_score_and_teacher_answers(self):
        plan = scoring()
        data = student_docx(content(), {'layout_preferences': {'paper_size': 'A4', 'columns': 1},
            'duration_minutes': 60, 'purpose': 'formal'}, plan, {}, None, confirmed=True)
        text = '\n'.join(p.text for p in Document(BytesIO(data)).paragraphs)
        self.assertIn('（2分）', text)
        teacher = teacher_answers_docx(content(), {'layout_preferences': {'paper_size': 'A4', 'columns': 1},
            'duration_minutes': 60, 'purpose': 'formal'}, plan,
            {'items': [{'node_id': 'q1', 'answer': 'A', 'rubric': '选A得2分', 'review_status': 'PASS'}]})
        assert_docx(teacher)

    def test_answer_sheet_keeps_option_and_question(self):
        data = answer_sheet_docx(content(), {'layout_preferences': {'paper_size': 'A4', 'columns': 1},
            'duration_minutes': 60, 'purpose': 'formal'}, None, {}, None, confirmed=False)
        text = '\n'.join(p.text for p in Document(BytesIO(data)).paragraphs)
        self.assertIn('A. 选项一', text)
        self.assertIn('第1题', text)

    def test_partial_draft_is_labelled(self):
        data = student_docx(content(status='PARTIAL'), {'layout_preferences': {'paper_size': 'A4', 'columns': 1},
            'duration_minutes': 60, 'purpose': 'formal'}, None, {}, None, confirmed=False)
        text = '\n'.join(p.text for p in Document(BytesIO(data)).paragraphs)
        self.assertIn('未完整', text)


if __name__ == '__main__':
    unittest.main()
