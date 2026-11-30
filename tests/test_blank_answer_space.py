import unittest
from docx import Document
from services.draft_first.blank_answer_space import render_blank_answer_space
from services.draft_first.render_student import _render_node

class BlankAnswerSpaceTests(unittest.TestCase):
    def test_blank_preserves_rows_without_rules(self):
        doc = Document()
        node = {'node_id': 'a', 'text': '作答区：\n' + '\n'.join(['________________'] * 8)}
        self.assertTrue(render_blank_answer_space(doc, node))
        self.assertEqual(len(doc.paragraphs), 8)
        self.assertFalse(any(p.text for p in doc.paragraphs))
        self.assertFalse(doc.element.xpath('.//w:pBdr'))
    def test_semantic_instructions_are_not_deleted(self):
        self.assertFalse(render_blank_answer_space(Document(), {'node_id': 'a', 'text': '请画出函数图象：____'}))
    def test_student_renderer_does_not_add_long_rule(self):
        doc = Document()
        node = {'node_id':'a','kind':'answer_space','text':'作答区：\n______','parent_id':None,'order':0}
        _render_node(doc, {'nodes':[node]}, node, {}, None, {})
        self.assertEqual(len(doc.paragraphs),3)
        self.assertFalse(any(p.text for p in doc.paragraphs))
