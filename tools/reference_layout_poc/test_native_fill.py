"""Sample-specific native layout safety checks; no provider calls or model loads."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import jsonschema
from lxml import etree as ET

from services.reference_layout.native_contract import build_contract
from services.reference_layout.native_fill import build_student
from services.reference_layout.native_model import NS, analyze, q
from services.reference_layout.native_text import fill_paragraph, reject_unsafe_fields

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'uploads/templates/2b12d157-5b0c-43af-8928-ed2ad002d63a/80b2a523-f38c-4dba-a02f-0f9e669c100d.docx'
CONTENT = ROOT/'acceptance-runs/four-library-20261015/native-sample/content.json'


class NativeFillTests(unittest.TestCase):
    def test_other_source_rejected_before_sample_semantics(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)/'other.docx'
            source.write_bytes(b'not the supported source')
            with self.assertRaisesRegex(ValueError,'SAMPLE_SPECIFIC_UNSUPPORTED_SOURCE'):
                analyze(source)

    def test_exact_emphasis_spans_do_not_mark_neighbor_characters(self):
        paragraph = ET.Element(q('p'))
        run = ET.SubElement(paragraph,q('r'))
        ET.SubElement(ET.SubElement(run,q('rPr')),q('em'),{q('val'):'dot'})
        ET.SubElement(run,q('t')).text = '原来内容'
        fill_paragraph(paragraph,['新【词】尾'])
        runs = paragraph.findall('w:r',NS)
        marked = [''.join(run.xpath('.//w:t/text()',namespaces=NS)) for run in runs
                  if run.find('w:rPr/w:em',NS) is not None]
        self.assertEqual(marked,['词'])
        self.assertEqual(''.join(paragraph.xpath('.//w:t/text()',namespaces=NS)),'新词尾')

    def test_explicit_newlines_become_breaks_without_moving_inline_figure(self):
        paragraph=ET.Element(q('p'))
        ET.SubElement(ET.SubElement(paragraph,q('r')),q('t')).text='前段'
        figure=ET.SubElement(ET.SubElement(paragraph,q('r')),q('drawing'))
        ET.SubElement(figure,'{'+NS['a']+'}blip',{'{'+NS['r']+'}embed':'new-id'})
        ET.SubElement(ET.SubElement(paragraph,q('r')),q('t')).text='后段'
        fill_paragraph(paragraph,['新前\n段','新后\n段'])
        self.assertEqual(len(paragraph.xpath('.//w:br',namespaces=NS)),2)
        self.assertEqual(len(paragraph.xpath('.//w:drawing',namespaces=NS)),1)
        self.assertEqual(paragraph[1].find('w:drawing',NS),figure)
        self.assertFalse(any('\n' in (node.text or '') for node in paragraph.xpath('.//w:t',namespaces=NS)))

    def test_source_spacer_font_and_local_semantics_do_not_pollute_new_words(self):
        paragraph=ET.Element(q('p'))
        for value,size in [('正文内容','24'),('      ','32')]:
            run=ET.SubElement(paragraph,q('r'))
            properties=ET.SubElement(run,q('rPr'))
            ET.SubElement(properties,q('sz'),{q('val'):size})
            if size=='32':
                ET.SubElement(properties,q('b'))
                ET.SubElement(properties,q('u'),{q('val'):'single'})
            ET.SubElement(run,q('t')).text=value
        fill_paragraph(paragraph,['全新正文内容'])
        self.assertEqual(paragraph.xpath('.//w:sz/@w:val',namespaces=NS),['24'])
        self.assertFalse(paragraph.xpath('.//w:b|.//w:u|.//w:em',namespaces=NS))

    def test_unknown_fields_are_rejected(self):
        paragraph = ET.Element(q('p'))
        field = ET.SubElement(paragraph,q('fldSimple'),{q('instr'):'INCLUDETEXT "old.docx"'})
        ET.SubElement(ET.SubElement(field,q('r')),q('t')).text = 'cached old text'
        with self.assertRaisesRegex(ValueError,'Unknown field code'):
            reject_unsafe_fields(paragraph)

    def test_oversized_text_rejected_without_font_shrink(self):
        content = json.loads(CONTENT.read_text())
        content['slots']['b000']=['溢出'*100]
        model,_ = analyze(SOURCE)
        schema,_ = build_contract(model)
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.Draft202012Validator(schema).validate(content)

    def test_full_fill_strips_answers_history_and_replaces_every_student_asset(self):
        content = json.loads(CONTENT.read_text())
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)/'student.docx'
            report = build_student(SOURCE,content,target)
            with ZipFile(target) as package, ZipFile(SOURCE) as original:
                names = set(package.namelist())
                self.assertFalse(any('comment' in name.lower() or 'customXml' in name for name in names))
                document = ET.fromstring(package.read('word/document.xml'))
                source = ET.fromstring(original.read('word/document.xml'))
                text = ''.join(document.xpath('//w:t/text()',namespaces=NS))
                self.assertNotIn('答案解析',text)
                self.assertNotIn('★',text)
                self.assertEqual(len(report['old_star_ratings_cleared']),18)
                self.assertEqual(len(report['replaced_content_slots']),108)
                self.assertEqual(len(report['new_figures']),6)
                media = [name for name in names if name.startswith('word/media/')]
                self.assertEqual(len(media),6)
                self.assertTrue(all(package.read(name)!=original.read(name) for name in media))
                original_section = source.xpath('//w:pPr/w:sectPr',namespaces=NS)[0]
                new_section = document.find('w:body/w:sectPr',NS)
                for tag in ['pgSz','pgMar','cols','docGrid']:
                    self.assertEqual(ET.tostring(original_section.find('w:'+tag,NS)),
                                     ET.tostring(new_section.find('w:'+tag,NS)))
                self.assertEqual(len(document.xpath('//w:tbl',namespaces=NS)),3)
                self.assertFalse(document.xpath('//w:ins|//w:del|//w:commentReference',namespaces=NS))
                self.assertFalse(document.xpath('//w:trHeight[@w:hRule="exact"]',namespaces=NS))
                self.assertEqual(document.find('w:body',NS)[45].find('w:pPr/w:keepNext',NS).get(q('val')),'1')
                body=document.find('w:body',NS)
                self.assertEqual(body[84].find('w:pPr/w:keepNext',NS).get(q('val')),'1')
                self.assertIsNotNone(body[85].find('w:tr/w:trPr/w:cantSplit',NS))
                self.assertEqual(len(body[64].xpath('./w:tr/w:trPr/w:tblHeader[@w:val="1"]',namespaces=NS)),2)
                old_answers = ''.join(source.find('w:body',NS)[88].xpath('.//w:t/text()',namespaces=NS))
                self.assertNotIn(old_answers,text)


if __name__=='__main__':
    unittest.main()
