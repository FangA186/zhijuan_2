import unittest
from io import BytesIO
from docx import Document
from services.draft_first.render_teacher import teacher_answers_docx
from tests.test_draft_render import content
from tests.test_draft_answer_tree import node

class TeacherCoverageTests(unittest.TestCase):
    def paper(self):
        p=content();p['nodes']=[x for x in p['nodes'] if x['node_id'] in ('s1','q1')]
        p['nodes'] += [node('s-a','subquestion','q1',0,'第一小问','(1)'),node('s-b','subquestion','q1',1,'第二小问','(2)')]
        return p
    def answers(self):
        return {'items':[{'node_id':x,'answer':'测试答案','rubric':'测试标准','review_status':'REVIEW'} for x in ['s-a','s-b']]}
    def test_compound_heading_requires_no_separate_answer(self):
        d=Document(BytesIO(teacher_answers_docx(self.paper(),{},None,self.answers())))
        text='\n'.join(p.text for p in d.paragraphs)
        self.assertIn('第1题(1)',text);self.assertIn('第1题(2)',text)
    def test_missing_child_still_rejected(self):
        a=self.answers();a['items'].pop()
        with self.assertRaisesRegex(ValueError,'s-b'):teacher_answers_docx(self.paper(),{},None,a)
    def test_parent_with_own_answer_space_still_required(self):
        p=self.paper();p['nodes'].append(node('space','answer_space','q1',2))
        with self.assertRaisesRegex(ValueError,'q1'):teacher_answers_docx(p,{},None,self.answers())
    def test_unknown_and_duplicate_answers_rejected(self):
        for identity in ['unknown','s-a']:
            a=self.answers();a['items'].append({**a['items'][0],'node_id':identity})
            with self.assertRaises(ValueError):teacher_answers_docx(self.paper(),{},None,a)
    def test_independent_rubric_only_for_confirmed_score_owner(self):
        p=self.paper();p['nodes'].append(node('writing','paragraph','s1',3,'全卷书写'))
        a=self.answers();a['items'].append({'node_id':'writing','answer':'','rubric':'全卷整洁2分','review_status':'PASS'})
        scoring={'items':[{'kind':'independent','owner_node_ids':['writing'],'points_x100':200}]}
        d=Document(BytesIO(teacher_answers_docx(p,{},scoring,a)))
        self.assertIn('独立评分','\n'.join(p.text for p in d.paragraphs))
        with self.assertRaises(ValueError):teacher_answers_docx(p,{},None,a)
        a['items'].append(a['items'][-1])
        with self.assertRaises(ValueError):teacher_answers_docx(p,{},scoring,a)
    def test_answerable_question_cannot_have_empty_answer(self):
        a=self.answers();a['items'][0]['answer']=''
        with self.assertRaisesRegex(ValueError,'缺少参考答案'):
            teacher_answers_docx(self.paper(),{},None,a)
