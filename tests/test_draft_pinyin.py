import unittest
from docx import Document
from docx.oxml.ns import qn
from services.draft_first.pinyin_text import has_pinyin, LATIN_FACE
from services.draft_first.source_typography import set_run_style
from services.draft_first.word_inplace.render import set_paragraph_text
from services.draft_first.word_inplace.preview_v2.styles import _apply


def run_fonts(run):
    fonts = run._r.find(qn('w:rPr')).find(qn('w:rFonts'))
    return {key.rsplit('}', 1)[-1]: value for key, value in fonts.attrib.items()}


def element_fonts(run):
    fonts = run.find(qn('w:rPr')).find(qn('w:rFonts'))
    return {key.rsplit('}', 1)[-1]: value for key, value in fonts.attrib.items()}


class PinyinDetection(unittest.TestCase):
    def test_tone_marked_pinyin_detected_but_not_plain_latin(self):
        self.assertTrue(has_pinyin('pú gōng yīng'))
        self.assertTrue(has_pinyin('满载而归（mǎn zǎi ér guī）'))
        self.assertFalse(has_pinyin('English words and 12 units'))
        self.assertFalse(has_pinyin('NaCl H2SO4'))


class PinyinRunStyle(unittest.TestCase):
    def test_set_run_style_keeps_latin_face_for_pinyin(self):
        doc = Document()
        run = doc.add_paragraph().add_run('pú gōng yīng')
        set_run_style(run, {'family': '宋体', 'size_pt': 12.0, 'bold': False})
        self.assertEqual(run_fonts(run)['ascii'], LATIN_FACE)
        self.assertEqual(run_fonts(run)['eastAsia'], '宋体')

    def test_set_paragraph_text_marks_pinyin_latin(self):
        doc = Document()
        p = doc.add_paragraph()
        set_paragraph_text(p._p, '我们的校园里有pú gōng yīng')
        run = p._p.find(qn('w:r'))
        self.assertEqual(element_fonts(run)['ascii'], LATIN_FACE)

    def test_preview_role_style_preserves_pinyin_latin(self):
        doc = Document()
        p = doc.add_paragraph()
        run = p.add_run('中（pú gōng yīng）')
        rpr = ('<w:rPr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
               '<w:rFonts w:ascii="宋体" w:hAnsi="宋体" w:eastAsia="宋体"/>'
               '<w:sz w:val="24"/></w:rPr>')
        _apply(p._p, {'pPr': None, 'rPr': rpr})
        self.assertEqual(p.text, '中（pú gōng yīng）')
        chinese, pinyin, closing = p.runs
        for part in (chinese, closing):
            self.assertEqual(run_fonts(part)['ascii'], '宋体')
            self.assertFalse(part.font.no_proof)
        self.assertEqual(pinyin.text, 'pú gōng yīng')
        self.assertEqual(run_fonts(pinyin)['hAnsi'], LATIN_FACE)
        self.assertTrue(pinyin.font.no_proof)

    def test_material_and_continuation_apply_fonts_after_inserting_text(self):
        from services.draft_first.word_inplace.preview_v2.blocks import make_paragraph
        from docx.text.paragraph import Paragraph
        doc = Document()
        proto = {'rPr': '<w:rPr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                 '<w:rFonts w:hAnsi="宋体" w:asciiTheme="minorHAnsi"/><w:sz w:val="28"/></w:rPr>'}
        value = '（1）kuān kuò（　）与 fēng píng làng jìng。'
        paragraph = Paragraph(make_paragraph(doc, proto, value), doc)
        self.assertEqual(paragraph.text, value)
        for run in paragraph.runs:
            self.assertEqual(run.font.size.pt, 14)
            if has_pinyin(run.text):
                self.assertEqual(run_fonts(run), dict.fromkeys(('ascii', 'hAnsi', 'eastAsia'), LATIN_FACE))
                self.assertTrue(run.font.no_proof)
            else:
                self.assertEqual(run_fonts(run)['hAnsi'], '宋体')



if __name__ == '__main__':
    unittest.main()