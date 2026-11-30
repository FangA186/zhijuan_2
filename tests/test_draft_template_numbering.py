from unittest import TestCase
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from services.draft_first.template_typography import apply_body_style


class SourceNumbering(TestCase):
    def test_source_numbering_cannot_number_public_text_or_answer_lines(self):
        doc=Document();prototype=doc.add_paragraph('源段落')
        numbering=OxmlElement('w:numPr');number_id=OxmlElement('w:numId')
        number_id.set(qn('w:val'),'7');numbering.append(number_id)
        prototype._p.get_or_add_pPr().append(numbering)
        current=[doc.add_paragraph('第1题 正文'),doc.add_paragraph('阅读正文'),doc.add_paragraph('________')]
        apply_body_style(doc,[p._p for p in current],prototype._p)
        self.assertEqual([p._p.xpath('./w:pPr/w:numPr/w:numId/@w:val') for p in current],[['0'],['0'],['0']])
        self.assertEqual(prototype._p.xpath('./w:pPr/w:numPr/w:numId/@w:val'),['7'])
        self.assertEqual(current[0].text,'第1题 正文')
