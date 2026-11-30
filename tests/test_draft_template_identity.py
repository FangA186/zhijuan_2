import unittest
from docx import Document
from docx.oxml import OxmlElement
from services.draft_first.template_fields import clone_frame, FIELDS
from services.draft_first.template_identity import blank_identity_text


class IdentityHeaderTests(unittest.TestCase):
    def render(self, text, field='student_name'):
        d=Document();p=d.add_paragraph(text)
        clone=clone_frame(p._p, {'p2':p._p}, [{'paragraph_id':'p2','field':field}], FIELDS, d)
        return ''.join(clone.xpath('.//w:t/text()'))

    def test_combined_source_fields_survive_single_semantic_label(self):
        text='学校：________________　班级：________　姓名：____________　考号：____________'
        for field in ('student_name','student_class','student_number'):
            self.assertEqual(self.render(text,field),text)

    def test_preserve_single_field_blank_length(self):
        self.assertEqual(self.render('姓名：________________'), '姓名：________________')

    def test_arbitrary_source_text_never_copied(self):
        for text in ('姓名：张三 学校：某学校', '答案：A', '姓名：___ 答案：A', '姓名：___ 注意事项：秘密'):
            self.assertEqual(self.render(text),'姓名：________')

    def test_field_instructions_never_reused(self):
        p=Document().add_paragraph('姓名：________')
        p.runs[0]._r.append(OxmlElement('w:fldChar'))
        self.assertIsNone(blank_identity_text(p._p))

    def test_blank_is_not_identity(self):
        self.assertIsNone(blank_identity_text(Document().add_paragraph('____')._p))


if __name__=='__main__': unittest.main()
