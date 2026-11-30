import unittest
from io import BytesIO
from docx import Document
from services.draft_first.render_student import student_docx,answer_sheet_docx
from tests.test_draft_render import content

class OptionLabelTests(unittest.TestCase):
    def test_separate_option_label_survives_both_exports(self):
        paper=content()
        for n in paper['nodes']:
            if n['kind']=='option':n['number_label'],n['text']=n['text'].split('. ',1)
        for renderer in (student_docx,answer_sheet_docx):
            d=Document(BytesIO(renderer(paper,{},None,{},None,confirmed=False)))
            text='\n'.join(p.text for p in d.paragraphs)
            self.assertIn('A. 选项一',text);self.assertIn('B. 选项二',text)
    def test_option_prefix_is_not_duplicated(self):
        paper=content()
        for n in paper['nodes']:
            if n['kind']=='option':n['number_label']=n['text'][0]
        d=Document(BytesIO(student_docx(paper,{},None,{},None,confirmed=False)))
        text='\n'.join(p.text for p in d.paragraphs)
        self.assertNotIn('A. A.',text)
