from io import BytesIO
from unittest import TestCase
from docx import Document
from docx.oxml.ns import qn
from hashlib import sha256
from services.draft_first.container_binding import compile_container_binding
from tests.test_draft_template_render import inputs
from services.draft_first.render_template import render_template_docx
from services.draft_first.docx_helpers import pdf_from_docx
from services.draft_first.template_quality import check_template_output


class Quality(TestCase):
    def setUp(self):
        self.raw,self.content,self.binding=inputs()
        # Mechanical coverage/geometry tests use an explicitly named available
        # fixture font. Production source identities are tested independently.
        fixture=Document(BytesIO(self.raw))
        for element in [fixture.element, fixture.styles.element]:
            for fonts in element.iter(qn('w:rFonts')):
                fonts.attrib.clear()
                for script in ('ascii','hAnsi','eastAsia','cs'):
                    fonts.set(qn('w:'+script), 'Songti SC')
        buf=BytesIO();fixture.save(buf);self.raw=buf.getvalue()
        proposal=self.binding['proposal'];proposal['source_sha256']=sha256(self.raw).hexdigest()
        self.binding=compile_container_binding(self.raw,self.content,proposal)
        self.docx=render_template_docx(self.raw,self.binding,self.content,{'duration_minutes':90},None,{},None)
        self.source_pdf=pdf_from_docx(self.raw)
        self.pdf=pdf_from_docx(self.docx)

    def test_complete_content_passes_mechanical_but_requires_visual_review(self):
        result=check_template_output(self.raw,self.docx,self.content,self.source_pdf,self.pdf)
        self.assertEqual(result['status'],'PASS')
        self.assertEqual(result['visual_review'],'REQUIRED')
        self.assertEqual(result['wps_review'],'REQUIRED')

    def test_missing_current_text_and_picture_fail_closed(self):
        doc=Document(BytesIO(self.docx))
        for p in doc.paragraphs:
            if '当前公开阅读正文' in p.text:p._p.getparent().remove(p._p)
        buf=BytesIO();doc.save(buf)
        result=check_template_output(self.raw,buf.getvalue(),self.content,self.source_pdf,self.pdf)
        self.assertEqual(result['status'],'FAIL');self.assertIn('reading',result['missing_word_nodes'])
        self.content['nodes'].append({'node_id':'figure','kind':'image','text':'','asset':{'asset_id':'required'}})
        result=check_template_output(self.raw,self.docx,self.content,self.source_pdf,self.pdf)
        self.assertIn('题意图片数量不匹配',result['issues'])

    def test_changed_geometry_is_not_accepted_as_same_template(self):
        doc=Document(BytesIO(self.docx));doc.sections[0].page_width//=2
        buf=BytesIO();doc.save(buf)
        result=check_template_output(self.raw,buf.getvalue(),self.content,self.source_pdf,self.pdf)
        self.assertFalse(result['geometry_preserved']);self.assertEqual(result['status'],'FAIL')

    def test_label_only_answer_area_cannot_pass_text_coverage_gate(self):
        next(n for n in self.content['nodes'] if n['kind']=='answer_space')['text']='作文格（不少于400字）'
        result=check_template_output(self.raw,self.docx,self.content,self.source_pdf,self.pdf)
        self.assertTrue(any('没有实际书写行' in issue for issue in result['issues']))

    def test_layout_only_expansion_keeps_content_and_geometry_checks(self):
        from pypdf import PdfReader, PdfWriter
        writer = PdfWriter()
        for _ in range(12):
            for page in PdfReader(BytesIO(self.pdf)).pages:
                writer.add_page(page)
        expanded = BytesIO()
        writer.write(expanded)
        legacy = check_template_output(self.raw,self.docx,self.content,self.source_pdf,expanded.getvalue())
        self.assertEqual(legacy['status'],'FAIL')
        self.assertTrue(any('PDF分页' in issue for issue in legacy['issues']))
        layout = check_template_output(self.raw,self.docx,self.content,self.source_pdf,expanded.getvalue(),
                                       reference_mode='layout_only')
        self.assertEqual(layout['status'],'PASS')
        self.assertEqual(layout['page_count_format'],'pdf')
        self.assertTrue(layout['warnings'])
        self.content['nodes'].append({'node_id':'lost', 'kind':'paragraph', 'text':'INTENTIONALLY MISSING'})
        broken = check_template_output(self.raw,self.docx,self.content,self.source_pdf,expanded.getvalue(),
                                       reference_mode='layout_only')
        self.assertEqual(broken['status'],'FAIL')
        self.assertIn('lost',broken['missing_pdf_nodes'])
        document=Document(BytesIO(self.docx))
        document.sections[0].page_width//=2
        changed=BytesIO()
        document.save(changed)
        broken=check_template_output(self.raw,changed.getvalue(),self.content,self.source_pdf,expanded.getvalue(),
                                      reference_mode='layout_only')
        self.assertFalse(broken['geometry_preserved'])
