from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
from services.draft_first.source_typography import source_typography, set_run_style
from services.draft_first.template_fonts import apply_font_profile
from services.draft_first.template_typography import apply_body_style
from services.draft_first.docx_helpers import bookmarked_paragraph, new_document
from services.draft_first.artifact_worker import _companion_spec


class Typography(TestCase):
    def source(self):
        d=Document()
        for text,family,size,bold in [('试卷','宋体',18,True),('题目正文','宋体',12,False),('阅读材料正文','楷体',12,False)]:
            r=d.add_paragraph().add_run(text);r.font.name=family;r.font.size=Pt(size);r.bold=bold
        b=BytesIO();d.save(b)
        p={'sections':[{'body_style_block_id':'b1'},{'body_style_block_id':'b2'}],
           'source_blocks':[{'fields':[{'field':'title','paragraph_id':'p0'}]}]}
        return d,source_typography(b.getvalue(),p)

    def test_source_song_and_kai_remain_distinct(self):
        _,p=self.source()
        self.assertEqual({k:p['body'][k] for k in ('family','size_pt','bold')},{'family':'宋体','size_pt':12.0,'bold':False})
        self.assertEqual(p['material']['family'],'楷体')
        self.assertEqual(p['title']['size_pt'],18)

    def test_material_is_kai_but_question_is_regular_song(self):
        source,p=self.source();d=Document()
        nodes=[{'node_id':'q','kind':'question','parent_id':'s','order':0,'text':'阅读'},
               {'node_id':'p','kind':'paragraph','parent_id':'q','order':0,'text':'材料正文'*30},
               {'node_id':'sub','kind':'subquestion','parent_id':'q','order':1,'text':'回答问题'}]
        paras=[bookmarked_paragraph(d,n,n['text'],bold=True) for n in nodes]
        apply_body_style(d,[x._p for x in paras],source.paragraphs[2]._p,{'nodes':nodes},p)
        self.assertEqual([x.runs[0].font.name for x in paras],['宋体','楷体','宋体'])
        self.assertTrue(all(x.runs[0].font.size.pt==12 and not x.runs[0].bold for x in paras))

    def test_companion_title_and_body_match_student_profile(self):
        _,p=self.source();spec=_companion_spec({'duration_minutes':90},{'compiled':{'typography':p}})
        d=new_document(spec,'同一试卷','说明')
        self.assertEqual(d.styles['Title'].font.size.pt,18)
        self.assertFalse(any(k.endswith('Theme') for k in d.styles['Title'].element.rPr.rFonts.attrib))
        self.assertEqual(d.styles['Normal'].font.size.pt,12)
        self.assertFalse(d.styles['Normal'].font.bold)
        self.assertEqual(d.styles['Title'].element.rPr.rFonts.get(qn('w:eastAsia')),'宋体')
        self.assertIsNone(_companion_spec({}, {'compiled':None})['layout_preferences']['typography'])

    def test_package_font_normalization_does_not_erase_kai(self):
        d,p=self.source();set_run_style(d.paragraphs[2].runs[0],p['material'])
        b=BytesIO();d.save(b);out=Document(BytesIO(apply_font_profile(b.getvalue())))
        r=out.paragraphs[2].runs[0]
        self.assertEqual(r.font.name,'楷体')
        self.assertEqual(r._r.rPr.rFonts.get(qn('w:ascii')),'楷体')
