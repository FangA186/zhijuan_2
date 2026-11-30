"""Real OOXML tab controls split owned parts without destroying their layout."""
from io import BytesIO
from zipfile import ZipFile
import unittest
from docx import Document
from lxml import etree as ET
from services.reference_layout.native_manifest import compile_native_manifest, native_source_inventory, source_tree
from services.reference_layout.native_model import q,NS,parts
from services.reference_layout.native_render import render_native_public
from tests.test_native_public_renderer import question


def source_tabs(mixed=False):
    doc=Document();p=doc.add_paragraph()
    for i,letter in enumerate('ABCD'):
        p.add_run(letter+'．OLD_PRIVATE'+letter)
        if i<3:
            if mixed:p.runs[-1].add_tab()
            else:p.add_run().add_tab()
    # Paragraph tab-stop properties are geometry, not content delimiters.
    tabs=ET.SubElement(p._p.get_or_add_pPr(),q('tabs'))
    ET.SubElement(tabs,q('tab'),{q('val'):'left',q('pos'):'1500'})
    doc.add_paragraph('OLD_STEM')
    out=BytesIO();doc.save(out);return out.getvalue()


class NativeTabPartTests(unittest.TestCase):
    def test_real_tab_runs_split_four_parts_and_render_stays_in_source_positions(self):
        raw=source_tabs();before=bytes(raw)
        self.assertEqual(native_source_inventory(raw)['paragraphs'][0]['inline_text_parts'],4)
        _,nodes=source_tree(raw);self.assertEqual(len(parts(nodes['xml-p1'])),4)
        selectors=[f'q/option/{letter}/0' for letter in 'ABCD']
        structure={'sections':[{'questions':[{'id':'q','kind':'single_choice'}]}]}
        manifest=compile_native_manifest(raw,structure,[{'paragraph_id':'xml-p1','action':'replace','selectors':selectors},
            {'paragraph_id':'xml-p2','action':'replace','selectors':['q/prompt/0']}])
        value=question();value.update(local_id='q',kind='single_choice',
            options=[{'id':letter,'content':[{'type':'text','text':'NEW'+letter}]} for letter in 'ABCD'])
        output=render_native_public(raw,structure,manifest,[value])
        self.assertEqual(Document(BytesIO(output)).paragraphs[0].text,'A．NEWA\tB．NEWB\tC．NEWC\tD．NEWD')
        _,new=source_tree(output)
        self.assertEqual(len(new['xml-p1'].findall('w:r/w:tab',NS)),3)
        self.assertEqual(len(new['xml-p1'].findall('w:pPr/w:tabs/w:tab',NS)),1)
        self.assertEqual(raw,before)
        self.assertNotIn('OLD_PRIVATE',Document(BytesIO(output)).paragraphs[0].text)

    def test_mixed_text_tab_run_splits_losslessly_with_original_properties_and_geometry(self):
        from services.reference_layout.native_text import fill_paragraph
        raw=source_tabs(mixed=True);before=bytes(raw)
        _,ps=source_tree(raw);p=ps['xml-p1']
        original_props=ET.tostring(p.find(q('pPr')))
        original_tab_styles=[ET.tostring(t.getparent().find(q('rPr'))) if t.getparent().find(q('rPr')) is not None else None
                             for t in p.findall('w:r/w:tab',NS)]
        self.assertEqual(len(parts(p)),4)
        fill_paragraph(p,['NEW'+letter for letter in 'ABCD'])
        self.assertEqual(ET.tostring(p.find(q('pPr'))),original_props)
        self.assertEqual([ET.tostring(t.getparent().find(q('rPr'))) if t.getparent().find(q('rPr')) is not None else None
                          for t in p.findall('w:r/w:tab',NS)],original_tab_styles)
        sequence=[n.tag.split('}')[-1] for r in p.findall(q('r')) for n in r if n.tag != q('rPr')]
        self.assertEqual(sequence,['t','tab','t','tab','t','tab','t'])
        self.assertNotIn('OLD_PRIVATE',ET.tostring(p).decode())
        self.assertEqual(raw,before)

    def test_mixed_tab_with_unsupported_field_drawing_or_break_remains_rejected(self):
        from tests.native_textbox_fixtures import mutate
        raw=source_tabs(mixed=True)
        for tag in ('fldChar','drawing','br'):
            bad=mutate(raw,lambda root:ET.SubElement(root.find('.//w:r/w:tab',NS).getparent(),q(tag)))
            with self.subTest(tag=tag),self.assertRaisesRegex(ValueError,'TAB_RUN_UNSUPPORTED'):
                native_source_inventory(bad)
