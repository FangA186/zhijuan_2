from unittest import TestCase
from docx import Document
from services.draft_first.template_fields import clone_frame
from services.draft_first.render_student import _render_node
from docx.text.paragraph import Paragraph


class KeepTogether(TestCase):
    def test_section_heading_and_instructions_share_one_page(self):
        d=Document();p=d.add_paragraph('section')
        frame=clone_frame(p._p,{'p':p._p},[{'paragraph_id':'p','field':'section_title'}],
                          {'section_title':'三、解答题\n写出过程'},d,section_id='s')
        paragraph=Paragraph(frame,d)
        self.assertTrue(paragraph.paragraph_format.keep_with_next)
        self.assertTrue(paragraph.paragraph_format.keep_together)

    def test_short_question_does_not_leave_a_subpart_on_next_page(self):
        for text,expected in [('题干\n（1）第一问\n（2）第二问',True),('长材料'*500,False)]:
            d=Document();node={'node_id':'q','kind':'question','parent_id':None,'order':0,'number_label':'1','text':text}
            _render_node(d,{'nodes':[node]},node,{},None,{})
            self.assertIs(d.paragraphs[0].paragraph_format.keep_together,expected)

    def test_keep_flags_survive_native_package_export(self):
        from io import BytesIO
        from tests.test_draft_template_render import inputs
        from services.draft_first.render_template import render_template_docx
        from services.draft_first.docx_helpers import node_bookmark
        raw,content,binding=inputs()
        result=Document(BytesIO(render_template_docx(raw,binding,content,{'duration_minutes':90},None,{},None)))
        for node in content['nodes']:
            if node['kind'] not in {'section','question','subquestion'}:continue
            name=node_bookmark(node['node_id'])
            element=next(p for p in result.element.body.iter() if p.tag.endswith('}p')
                         and name in p.xpath('./w:bookmarkStart/@w:name'))
            self.assertTrue(Paragraph(element,result).paragraph_format.keep_together)
