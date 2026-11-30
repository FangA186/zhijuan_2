import unittest
from io import BytesIO
from docx import Document
from services.draft_first.render_student import answer_sheet_docx, student_docx
from tests.test_draft_render import content

class AnswerSpaceTests(unittest.TestCase):
    def test_authored_writing_space_is_preserved(self):
        paper=content();paper['nodes']=[n for n in paper['nodes'] if n['kind']!='option']
        space=next(n for n in paper['nodes'] if n['kind']=='answer_space')
        space['text']='作答区（不少于400字）\n'+'\n'.join('写作行'+str(i)+'_'*60 for i in range(12))
        d=Document(BytesIO(answer_sheet_docx(paper,{},None,{},None,confirmed=False)))
        text='\n'.join(p.text for p in d.paragraphs)
        for i in range(12):self.assertIn('写作行'+str(i),text)
        for render in (answer_sheet_docx, student_docx):
            doc = Document(BytesIO(render(paper,{},None,{},None,confirmed=False)))
            block = next(p for p in doc.paragraphs if '写作行11' in p.text)
            self.assertFalse(block.paragraph_format.keep_together)
    def test_unconfirmed_sheet_never_prints_independent_points(self):
        plan={'items':[{'kind':'independent','owner_node_ids':['s1'],'points_x100':200}]}
        d=Document(BytesIO(answer_sheet_docx(content(),{},plan,{},None,confirmed=False)))
        self.assertNotIn('2分','\n'.join(p.text for p in d.paragraphs))
