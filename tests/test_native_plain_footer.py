"""Only source-proven public footer captions may replace generic page fields."""
from io import BytesIO
from zipfile import ZipFile
import unittest
from unittest.mock import patch
from docx import Document
from docx.oxml import OxmlElement
from services.reference_layout.native_model import q
from services.reference_layout.native_plain_footer import restore_plain_public_footers,verify_plain_footer_pdf,_footer_lines


def document(prefix,field=False):
    doc=Document();doc.add_paragraph('Body');p=doc.sections[0].footer.paragraphs[0];p.add_run(prefix)
    if field:
        for name,value in [('fldChar','begin'),('instrText','PAGE'),('fldChar','separate'),('fldChar','end')]:
            node=OxmlElement('w:'+name)
            if name=='instrText':node.text=value
            else:node.set(q('fldCharType'),value)
            p.add_run()._r.append(node)
        p.add_run(' 页')
    out=BytesIO();doc.save(out);return out.getvalue()


class PlainFooterTests(unittest.TestCase):
    def test_dynamic_page_keeps_source_geometry_but_replaces_private_title(self):
        raw,report=restore_plain_public_footers(document('PRIVATE OLD TITLE  ·  第 ',True),document('safe'),'新学生卷','地理')
        with ZipFile(BytesIO(raw)) as z:text=z.read('word/footer1.xml').decode()
        self.assertIn('新学生卷',text);self.assertNotIn('PRIVATE',text);self.assertIn('PAGE',text)
        self.assertEqual(report['items'][0]['mode'],'public_title_page')

    def test_static_dual_footer_requires_exact_public_subject_page_grammar(self):
        raw,report=restore_plain_public_footers(document('数学试题卷 第3页 共6页   数学试题卷 第4页 共6页'),document('safe'),'新卷','数学')
        self.assertEqual(report['items'][0]['pages'],[3,4])
        candidate=document('safe');actual,report=restore_plain_public_footers(document('数学试题卷 第3页 共6页 PRIVATE'),candidate,'新卷','数学')
        self.assertEqual(actual,candidate);self.assertEqual(report['items'],[])

    def test_missing_page_is_not_accepted(self):
        report={'items':[{'mode':'static_subject_pages','subject':'数学','pages':[3,4],'total':6}]}
        with patch('services.reference_layout.native_plain_footer._footer_lines',return_value=['数学试题卷第1页共6页','','']):
            with self.assertRaisesRegex(ValueError,'PAGINATION_MISSING'):verify_plain_footer_pdf(b'fixture',report)

    def test_visual_reading_order_not_arbitrary_pdf_object_order(self):
        text='数学卷试题';xs=[0,10,40,20,30]
        class Text:
            def count_chars(self):return len(text)
            def get_text_range(self,i,n):return text[i]
            def get_charbox(self,i):return (xs[i],20,xs[i]+9,30)
            def close(self):pass
        class Page:
            def get_textpage(self):return Text()
        class PDF:
            def __enter__(self):return [Page()]
            def __exit__(self,*args):pass
        with patch('services.reference_layout.native_plain_footer.pdfium.PdfDocument',return_value=PDF()):
            self.assertEqual(_footer_lines(b'fixture'),['数学试题卷'])
