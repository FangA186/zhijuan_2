"""Missing URI fallback must identify one complete, unique visible paragraph."""
from io import BytesIO
import unittest
from unittest.mock import patch
from docx import Document
from services.reference_layout.native_source_flow_glyphs import locate_whole_paragraphs


def document(values):
    doc=Document()
    for text in values:doc.add_paragraph(text)
    out=BytesIO();doc.save(out);return out.getvalue()


class GlyphIdentityTests(unittest.TestCase):
    def test_duplicate_xml_paragraphs_cannot_reuse_one_pdf_span(self):
        data=document(['Unique complete paragraph','Unique complete paragraph'])
        with self.assertRaisesRegex(ValueError,'XML_IDENTITY_AMBIGUOUS'):
            locate_whole_paragraphs(data,b'not-read',['xml-p1'],['xml-p1','xml-p2'],{0:[(0,1000)],1:[(0,1000)]},{})

    def test_another_longer_xml_paragraph_containing_pattern_is_ambiguous(self):
        data=document(['Complete paragraph marker','Prefix Complete paragraph marker suffix'])
        with self.assertRaisesRegex(ValueError,'XML_IDENTITY_AMBIGUOUS'):
            locate_whole_paragraphs(data,b'not-read',['xml-p1'],['xml-p1','xml-p2'],{0:[(0,1000)],1:[(0,1000)]},{})

    def test_partial_pdf_text_cannot_match_a_complete_xml_paragraph(self):
        import services.api.settings
        from services.template_documents.source_conversion import docx_to_pdf
        data=document(['Complete paragraph requires its final suffix'])
        pdf=docx_to_pdf(document(['Complete paragraph requires']))
        with self.assertRaisesRegex(ValueError,'MATCH_NOT_UNIQUE'):
            locate_whole_paragraphs(data,pdf,['xml-p1'],['xml-p1'],{0:[(0,1000)],1:[(0,1000)]},{})

    def test_tall_glyph_does_not_merge_two_separate_ink_lines(self):
        pattern='ABCDEFGHIJ';boxes=[(72,40,73,60)]+[(74+i,50,75+i,60) for i in range(4)]+[(80+i,35,81+i,45) for i in range(5)]
        class Text:
            def count_chars(self):return len(pattern)
            def get_text_range(self,index,count):return pattern[index:index+count]
            def get_charbox(self,index):return boxes[index]
            def close(self):pass
        class Page:
            def get_textpage(self):return Text()
        class Pdf:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def __iter__(self):return iter([Page()])
        with patch('services.reference_layout.native_source_flow_glyphs.pdfium.PdfDocument',return_value=Pdf()):
            with self.assertRaisesRegex(ValueError,'SINGLE_LINE_UNPROVEN'):
                locate_whole_paragraphs(document([pattern]),b'fixture',['xml-p1'],['xml-p1'],{0:[(0,1000)],1:[(0,1000)]},{})
