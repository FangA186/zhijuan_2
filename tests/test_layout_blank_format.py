from io import BytesIO
from unittest import TestCase
from docx import Document
from docx.oxml.ns import qn
from services.draft_first.blank_answer_space import render_blank_answer_space
from services.draft_first.blank_space_contract import assert_blank_spaces
from services.draft_first.formatting import apply_document_format
from services.draft_first.template_fields import clone_frame


class ProtectedLayout(TestCase):
    def test_prose_line_spacing_does_not_shrink_blank_response_rows(self):
        node={'node_id':'space','kind':'answer_space','text':'作答区：','parent_id':None,
              'format':{'line_spacing':1,'space_after_pt':0,'font_size_pt':8}}
        document=Document();render_blank_answer_space(document,node)
        apply_document_format(document,{'nodes':[node],'format':{}})
        from lxml import etree
        assert_blank_spaces(etree.fromstring(document.element.xml.encode()),{'nodes':[node]})

    def test_section_label_does_not_inherit_word_list_numbering(self):
        document=Document();paragraph=document.add_paragraph('old section')
        paragraph._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val=7
        frame=clone_frame(paragraph._p,{'p':paragraph._p},
            [{'paragraph_id':'p','field':'section_title'}],{'section_title':'二、填空题'},document,section_id='s')
        self.assertEqual(frame.find('.//'+qn('w:numId')).get(qn('w:val')),'0')
        self.assertEqual(''.join(frame.itertext()).count('二、填空题')>0,True)
