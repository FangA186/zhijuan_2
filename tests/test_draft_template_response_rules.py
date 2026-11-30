from unittest import TestCase
from docx import Document
from services.draft_first.template_answer_space import render_response_rules


class Rules(TestCase):
    def test_composition_keeps_24_rules_without_wrapping_literal_underscores(self):
        doc=Document();node={'node_id':'space','text':'不少于400字\n'+'\n'.join(['_'*80]*24)}
        self.assertTrue(render_response_rules(doc,node))
        self.assertEqual(len(doc.element.xpath('//w:pBdr/w:bottom')),24)
        self.assertEqual(''.join(doc.element.xpath('//w:t/text()')),'不少于400字')
        self.assertEqual(len(doc.element.xpath('//w:bookmarkStart')),1)

    def test_numbered_blanks_are_not_rewritten(self):
        doc=Document();node={'node_id':'space','text':'①____ ②____'}
        self.assertTrue(render_response_rules(doc,node))
        self.assertEqual(len(doc.paragraphs),1)
        self.assertEqual(doc.paragraphs[0].text,'①____ ②____')
