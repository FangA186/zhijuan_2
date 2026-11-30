"""Cached rendered-page markers survive output-only splitting, not real breaks."""
from io import BytesIO
import unittest
from docx import Document
from lxml import etree as ET
from services.reference_layout.native_manifest import compile_native_manifest, source_tree
from services.reference_layout.native_model import NS,q,parts
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_text import fill_paragraph
from tests.test_native_public_renderer import source,question
from tests.native_textbox_fixtures import mutate


def cache_source():
    def change(root):
        p=root.find('w:body/w:p',NS)
        props=ET.SubElement(p,q('pPr'));ET.SubElement(props,q('keepNext'))
        run=p.find(q('r'))
        properties=ET.Element(q('rPr'));ET.SubElement(properties,q('sz'),{q('val'):'24'})
        run.insert(0,properties)
        run.insert(1,ET.Element(q('lastRenderedPageBreak')))
    return mutate(source('OLD_PRIVATE_TEXT'),change)


class NativeCachedPageBreakTests(unittest.TestCase):
    def test_actual_cache_then_text_shape_has_one_part_and_is_preserved_in_public_render(self):
        raw=cache_source();before=bytes(raw)
        _,original=source_tree(raw);p=original['xml-p1']
        self.assertEqual(len(parts(p)),1)
        cached_style=ET.tostring(p.find('.//w:lastRenderedPageBreak',NS).getparent().find(q('rPr')))
        manifest=compile_native_manifest(raw,{},[{'paragraph_id':'xml-p1','action':'replace','selectors':['q1/prompt/0']}])
        result=render_native_public(raw,{},manifest,[question()])
        _,nodes=source_tree(result);rendered=nodes['xml-p1']
        self.assertEqual(len(parts(rendered)),1)
        controls=[n.tag for run in rendered.findall(q('r')) for n in run if n.tag!=q('rPr')]
        self.assertEqual(controls,[q('lastRenderedPageBreak'),q('t')])
        self.assertEqual(ET.tostring(rendered.find('.//w:lastRenderedPageBreak',NS).getparent().find(q('rPr'))),cached_style)
        self.assertEqual(ET.tostring(rendered.find(q('pPr'))),ET.tostring(p.find(q('pPr'))))
        self.assertNotIn('OLD_PRIVATE',ET.tostring(rendered).decode())
        self.assertEqual(Document(BytesIO(result)).paragraphs[0].text,'新的公开题面')
        self.assertEqual(raw,before)

    def test_cached_marker_never_makes_real_break_field_or_drawing_lossy_runs_acceptable(self):
        for tag in ('br','fldChar','drawing','object'):
            raw=mutate(cache_source(),lambda r:ET.SubElement(r.find('.//w:r/w:t',NS).getparent(),q(tag)))
            with self.subTest(tag=tag),self.assertRaisesRegex(ValueError,'RUN_UNSUPPORTED'):
                compile_native_manifest(raw,{},[{'paragraph_id':'xml-p1','action':'replace','selectors':['q1/prompt/0']}])
        raw=mutate(cache_source(),lambda r:r.find('.//w:lastRenderedPageBreak',NS).set('private','forbidden'))
        with self.assertRaises(ValueError):compile_native_manifest(raw,{},[
            {'paragraph_id':'xml-p1','action':'replace','selectors':['q1/prompt/0']}])
