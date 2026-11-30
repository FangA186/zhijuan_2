import unittest
from io import BytesIO
from docx import Document
from services.draft_first.render_student import student_docx
from tests.test_draft_render import content

class PaginationTests(unittest.TestCase):
    def test_page_fields_and_section_number_survive_docx(self):
        p=content();p['nodes'][0]['number_label']='一';p['nodes'][0]['text']='字词练习'
        d=Document(BytesIO(student_docx(p,{},None,{},None,confirmed=False)))
        self.assertIn('一、字词练习','\n'.join(x.text for x in d.paragraphs))
        self.assertEqual(d.sections[0].footer._element.xpath('//w:fldSimple/@w:instr'),['PAGE','NUMPAGES'])
        section = next(x for x in d.paragraphs if x.text == '一、字词练习')
        self.assertTrue(section.paragraph_format.keep_with_next)
        self.assertEqual(str(d.styles['Title'].font.color.rgb), '000000')
        self.assertFalse(d.styles['Title'].element.xpath('./w:pPr/w:pBdr'))
