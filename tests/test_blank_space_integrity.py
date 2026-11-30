import unittest
from io import BytesIO
from docx import Document
from docx.shared import Pt
from services.draft_first.blank_answer_space import render_blank_answer_space
from services.draft_first.docx_helpers import as_bytes, bookmarked_paragraph
from services.draft_first.word_quality import assert_word_output
from services.draft_first.template_quality import fragments

class Integrity(unittest.TestCase):
    def setUp(self):
        self.node={'node_id':'a','kind':'answer_space','text':'作答区：\n____\n____\n____'}
        self.content={'title':'试卷','status':'EDITABLE_DRAFT','nodes':[self.node]}
        self.doc=Document();self.doc.add_paragraph('试卷');render_blank_answer_space(self.doc,self.node)
        self.source=as_bytes(self.doc)
    def test_real_word_gate_accepts_blank_representation(self):
        assert_word_output(self.source,as_bytes(self.doc),self.content)
        self.assertEqual(fragments(self.node),[])
    def test_missing_row_rejected(self):
        p=self.doc.paragraphs[-1]._p;p.getparent().remove(p)
        with self.assertRaisesRegex(ValueError,'行数不足'):assert_word_output(self.source,as_bytes(self.doc),self.content)
    def test_shrunken_row_rejected(self):
        self.doc.paragraphs[-1].paragraph_format.line_spacing=Pt(1)
        with self.assertRaisesRegex(ValueError,'高度不足'):assert_word_output(self.source,as_bytes(self.doc),self.content)
    def test_text_and_rules_not_blank(self):
        self.doc.paragraphs[-1].add_run('_____')
        with self.assertRaisesRegex(ValueError,'占用'):assert_word_output(self.source,as_bytes(self.doc),self.content)
    def test_semantic_text_not_exempt(self):
        node={**self.node,'text':'说明理由\n____'}
        self.assertIn('说明理由',fragments(node))
        with self.assertRaisesRegex(ValueError,'Word内容缺失'):assert_word_output(self.source,as_bytes(self.doc),{**self.content,'nodes':[node]})
    def test_question_wording_never_exempt(self):
        self.assertEqual(fragments({**self.node,'kind':'question','text':'作答区：'}),['作答区：'])
