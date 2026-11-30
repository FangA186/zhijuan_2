"""User numbering preference: ASCII punctuation and exactly one space before stems."""
from io import BytesIO
import unittest
from docx import Document
from tests.word_inplace_fixtures import source_docx, content, spec
from services.draft_first.word_inplace import build_inplace_word

class NumberSpacing(unittest.TestCase):
    def test_source_fullwidth_stop_and_model_leading_spaces_are_normalized(self):
        paper=content()
        for n in paper['nodes']:
            if n['kind']=='question': n['text']=' \t\u3000'+n['text']
        paper['nodes'].append({'node_id':'part','kind':'subquestion','parent_id':'q3',
            'order':2,'number_label':'（1）','text':'  子题内容，正文标点保留。'})
        built=build_inplace_word(source_docx(),paper,spec(),None,{},None)
        texts=[p.text for p in Document(BytesIO(built['docx'])).paragraphs]
        self.assertTrue(any(t.startswith('1. 新题一') for t in texts),texts)
        self.assertTrue(any(t.startswith('2. 新题二') for t in texts))
        self.assertIn('(1) 子题内容，正文标点保留。',texts)
        self.assertFalse(any(t.startswith(('1．','1.  ','1.\t','（1）')) for t in texts))
        self.assertEqual(built['quality']['issues'],[])
