"""Multipart questions must render every public child once in the source Word."""
from io import BytesIO
from copy import deepcopy
import unittest
from docx import Document
from services.draft_first.word_inplace import build_inplace_word, InplaceUnsupported
from tests.word_inplace_fixtures import source_docx, content, spec


class MultipartWordTests(unittest.TestCase):
    def paper(self):
        paper=content()
        paper['nodes']=[n for n in paper['nodes'] if n['node_id']!='q3_space']
        paper['nodes'] += [
            {'node_id':'part1','kind':'subquestion','parent_id':'q3','order':1,'number_label':'（1）','text':'子题甲独立内容'},
            {'node_id':'part2','kind':'subquestion','parent_id':'q3','order':2,'number_label':'（2）','text':'子题乙独立内容'},
            {'node_id':'part1_a','kind':'option','parent_id':'part1','order':1,'number_label':'A','text':'子题选项甲'},
            {'node_id':'part1_b','kind':'option','parent_id':'part1','order':2,'number_label':'B','text':'子题选项乙'},
            {'node_id':'part2_space','kind':'answer_space','parent_id':'part2','order':1,'text':'____\n____\n____'},
        ]
        return paper

    def test_multipart_text_options_and_space_covered_once(self):
        paper=self.paper()
        result=build_inplace_word(source_docx(),paper,spec(),None,{},None,proposal=None)
        doc=Document(BytesIO(result['docx']))
        text=''.join(doc.element.xpath('//w:t/text()'))
        for token in ('子题甲独立内容','子题乙独立内容','子题选项甲','子题选项乙'):
            self.assertEqual(text.count(token),1,token)
        marks=doc.element.xpath('//w:bookmarkStart/@w:name')
        self.assertEqual(len(marks),len(paper['nodes']))
        self.assertEqual(len(marks),len(set(marks)))
        self.assertNotIn('旧题三',text)
        self.assertEqual(result['quality']['issues'],[])
        self.assertEqual(result['quality']['question_count'],3)

    def test_unsupported_nested_subquestion_still_rejected(self):
        paper=self.paper();paper['nodes'][ -1 ]['kind']='subquestion'
        with self.assertRaises(InplaceUnsupported):
            build_inplace_word(source_docx(),paper,spec(),None,{},None,proposal=None)
