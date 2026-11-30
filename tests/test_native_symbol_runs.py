"""A math fallback span must keep adjacent Chinese text and its original font size."""
import unittest
from lxml import etree as ET
from services.reference_layout.native_model import NS,q
from services.reference_layout.native_text import fill_paragraph


class NativeSymbolTests(unittest.TestCase):
    def test_circle_symbol_has_explicit_font_without_changing_adjacent_text_size(self):
        p=ET.fromstring(f'<w:p xmlns:w="{NS["w"]}"><w:r><w:rPr><w:sz w:val="22"/></w:rPr><w:t>原文</w:t></w:r></w:p>')
        fill_paragraph(p,['拱门截面所在的圆为⊙O，半径5m'])
        self.assertEqual(''.join(p.xpath('.//w:t/text()',namespaces=NS)),'拱门截面所在的圆为⊙O，半径5m')
        runs=p.findall('w:r',NS)
        self.assertEqual(len(runs),3)
        self.assertEqual(runs[1].find('w:rPr/w:rFonts',NS).get(q('eastAsia')),'Arial')
        self.assertIsNone(runs[0].find('w:rPr/w:rFonts',NS))
        self.assertTrue(all(r.find('w:rPr/w:sz',NS).get(q('val'))=='22' for r in runs))

    def test_score_before_question_body_remains_in_its_source_position(self):
        from services.reference_layout.native_score_labels import restore_score
        self.assertEqual(restore_score('22．（本小题满分 6 分）原文','22．新文','q22',{'q22':600}),
                         '22．（本小题满分 6 分）新文')
