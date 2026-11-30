"""Original exact-line offsets must reserve a visible area for new figure ink."""
from io import BytesIO
import math
import unittest
from lxml import etree as ET
from PIL import Image
from services.reference_layout.native_model import NS,q
from services.reference_layout.native_image_window import visible_top_ratio
from services.reference_layout.native_visible_figure import visible_scientific_png
from services.reference_layout.native_option_caption import add_option_caption
from services.scientific_diagrams_render import render_scientific
from tests.test_native_grouped_option_images import picture_source
from tests.test_native_figure_typesetting import formula


class ImageWindowTests(unittest.TestCase):
    def source(self,position=-20):
        raw,p,rid=picture_source();props=p.find('w:pPr',NS)
        if props is None:props=ET.Element(q('pPr'));p.insert(0,props)
        ET.SubElement(props,q('spacing'),{q('lineRule'):'exact',q('line'):'1152'})
        run=p.find('w:r',NS);rp=run.find('w:rPr',NS)
        if rp is None:rp=ET.Element(q('rPr'));run.insert(0,rp)
        ET.SubElement(rp,q('position'),{q('val'):str(position)})
        return p,rid

    def test_source_offset_reserves_top_inside_the_original_frame(self):
        p,rid=self.source()
        self.assertAlmostEqual(visible_top_ratio(p,rid,(288,57.6)),11/57.6)
        p.find('w:pPr/w:spacing',NS).set(q('lineRule'),'auto')
        self.assertEqual(visible_top_ratio(p,rid,(288,57.6)),0)

    def test_excessive_clipping_does_not_claim_safe_capacity(self):
        p,rid=self.source(-90)
        with self.assertRaisesRegex(ValueError,'WINDOW_UNSUPPORTED'):
            visible_top_ratio(p,rid,(288,57.6))

    def test_visible_typesetting_keeps_canvas_and_actual_minimum_label_size(self):
        spec=formula('x²');raw,_=render_scientific(spec)
        rendered,report=visible_scientific_png(raw,spec,(47.2,14.2),.2)
        im=Image.open(BytesIO(rendered)).convert('RGBA')
        self.assertEqual(im.size,(935,282))
        self.assertGreaterEqual(im.getchannel('A').getbbox()[1],math.ceil(282*.2))
        self.assertGreaterEqual(report['minimum_label_points'],6)
        self.assertEqual(report['source_frame_points'],[47.2,14.2])

    def test_caption_composition_leaves_source_hidden_band_empty(self):
        image=Image.new('RGBA',(200,120),(0,0,0,255));buffer=BytesIO();image.save(buffer,format='PNG')
        rendered=add_option_caption(buffer.getvalue(),'A',.8,(100,60),visible_top_ratio=.2)
        actual=Image.open(BytesIO(rendered)).convert('RGBA')
        self.assertIsNone(actual.getchannel('A').crop((0,0,200,24)).getbbox())
        with self.assertRaisesRegex(ValueError,'VISIBLE_WINDOW_INVALID'):
            add_option_caption(buffer.getvalue(),'A',.8,(100,60),visible_top_ratio=.9)
