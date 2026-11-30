from io import BytesIO
from unittest import TestCase
from docx import Document
from services.draft_first.answer_template_render import answer_card_content
from services.draft_first.visual_answer_template import build_visual_template
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.render_template import render_template_docx
from tests.test_draft_template_render import inputs


def fixture():
    _,paper,_=inputs()
    card=answer_card_content(paper)
    ref={'sha256':'a'*64,'visual':{'page_count':1,'page_size_pt':[595.28,841.89]}}
    style={'identity_fields':['name','class','number'],'title_alignment':'center','text_color':'000000','border_color':'000000','source_sha256':'a'*64,'complete':True,'reason':'','covered_pages':[1],'columns':1,
           'margin_pt':dict(top=30,bottom=30,left=30,right=30),'title_size_pt':18,'body_font':'宋体',
           'body_size_pt':12,'heading_size_pt':14,'line_spacing_pt':18,'choice_columns':4,
           'section_styles':[{'node_id':n['node_id'],'source_page':1,'answer_style':'grid','grid_columns':10,'row_height_pt':20}
                             for n in card['nodes'] if n['parent_id'] is None]}
    return card,ref,style


class AnswerTemplateVisual(TestCase):
    def test_editable_framework_uses_current_question_ids_not_original_prose(self):
        card,ref,style=fixture()
        source,proposal=build_visual_template(ref,card,style)
        binding=compile_container_binding(source,card,proposal)
        out=render_template_docx(source,binding,card,{'duration_minutes':60},None,{},None)
        doc=Document(BytesIO(out))
        self.assertAlmostEqual(doc.sections[0].page_width.pt,595.3,places=1)
        self.assertIn('答题卡', '\n'.join(p.text for p in doc.paragraphs))
        from services.draft_first.answer_tree import assert_answer_coverage
        assert_answer_coverage(doc,card)

    def test_incomplete_or_unread_page_never_passes(self):
        card,ref,style=fixture()
        for delta in [{'complete':False,'reason':'无法识别网格'}, {'covered_pages':[1,1]}, {'source_sha256':'b'*64}]:
            with self.assertRaises(ValueError): build_visual_template(ref,card,{**style,**delta})

    def test_public_card_removes_question_text_but_preserves_answer_spaces(self):
        _,paper,_=inputs(); card=answer_card_content(paper)
        for node in card['nodes']:
            if node['kind'] in {'question','subquestion','shared_material'}: self.assertEqual(node['text'],'')
        self.assertEqual({n['node_id'] for n in paper['nodes'] if n['kind']=='answer_space'},
                         {n['node_id'] for n in card['nodes'] if n['kind']=='answer_space' and not n['node_id'].startswith('card-space-')})
