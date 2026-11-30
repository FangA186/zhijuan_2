"""Check inherited-defect warnings without pretending XML equality is safe."""
import unittest
from xml.etree import ElementTree as ET

from .docx_facts import NS
from .layout_risks import table_height_risks


class FixedHeightRiskTests(unittest.TestCase):
    def fixture(self, rule):
        return ET.fromstring(f'''<w:tbl xmlns:w="{NS['w']}">
          <w:tblPr><w:tblCellMar><w:top w:w="120"/><w:bottom w:w="120"/></w:tblCellMar></w:tblPr>
          <w:tr><w:trPr><w:trHeight w:val="283" w:hRule="{rule}"/></w:trPr>
          <w:tc><w:p><w:r><w:rPr><w:sz w:val="24"/></w:rPr><w:t>中文□</w:t></w:r></w:p></w:tc>
          </w:tr></w:tbl>''')

    def test_exact_14pt_row_with_12pt_padding_cannot_fit_12pt_font(self):
        rows = table_height_risks(self.fixture('exact'), NS)
        cell = rows[0]['cells'][0]
        self.assertAlmostEqual(cell['available_text_height_pt'], 2.15)
        self.assertEqual(cell['risk'], 'FONT_HEIGHT_EXCEEDS_AVAILABLE')

    def test_minimum_height_does_not_claim_exact_height_overflow(self):
        self.assertEqual(table_height_risks(self.fixture('atLeast'), NS), [])


if __name__ == '__main__':
    unittest.main()
