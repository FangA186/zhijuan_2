"""A private crop is normalized only through retained frozen Word frame facts."""
import unittest
from services.reference_layout.native_source_flow_frames import corrected_crop_bounds


class CropFrameIdentityTests(unittest.TestCase):
    def facts(self):
        return [{'paragraph_id':'xml-p141','source_crop':{'l':0,'r':.4157,'t':0,'b':0},'frame_points':[200.677835,100.6]}]

    def test_source_unclipped_pdf_box_maps_to_one_retained_visible_frame(self):
        source=[874.95,566.504,1218.4,667.104]
        actual=[874.95,566.504,1075.627835,667.104]
        result=corrected_crop_bounds(source,self.facts(),[actual])
        self.assertIsNotNone(result)
        self.assertEqual(result[1],0)
        self.assertAlmostEqual(result[0][2],actual[2],places=5)

    def test_unknown_crop_or_changed_physical_frame_cannot_match(self):
        self.assertIsNone(corrected_crop_bounds([874.95,566.504,1218.4,667.104],self.facts(),[[874.95,566.504,1073,667.104]]))

    def test_duplicate_actual_frames_do_not_establish_occurrence_identity(self):
        box=[874.95,566.504,1075.627835,667.104]
        self.assertIsNone(corrected_crop_bounds([874.95,566.504,1218.4,667.104],self.facts(),[box,box]))

    def test_alternate_content_frame_is_included_and_changed_geometry_rejected(self):
        from io import BytesIO
        from docx import Document
        from lxml import etree as ET
        from services.reference_layout.native_linebox_probe import package,write_package
        from services.reference_layout.native_model import NS,q
        from services.reference_layout.native_source_flow_frames import frame_facts
        doc=Document();doc.add_paragraph('Frame owner');out=BytesIO();doc.save(out)
        files,root=package(out.getvalue());paragraph=root.find('.//w:p',NS)
        alternate=ET.SubElement(paragraph,'{http://schemas.openxmlformats.org/markup-compatibility/2006}AlternateContent')
        choice=ET.SubElement(alternate,'{http://schemas.openxmlformats.org/markup-compatibility/2006}Choice')
        drawing=ET.SubElement(ET.SubElement(choice,q('r')),q('drawing'))
        inline=ET.SubElement(drawing,'{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline')
        extent=ET.SubElement(inline,'{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent',cx='12700',cy='12700')
        source=write_package(files,root)
        self.assertEqual(frame_facts(source,source,['xml-p1'])['verified_occurrences'],1)
        extent.set('cx','25400')
        with self.assertRaisesRegex(ValueError,'FROZEN_FRAME_CHANGED'):
            frame_facts(source,write_package(files,root),['xml-p1'])
        extent.set('cx','12700')
        graphic=ET.SubElement(inline,'{'+NS['a']+'}graphic')
        ET.SubElement(graphic,'{'+NS['a']+'}srcRect',r='1000')
        with self.assertRaisesRegex(ValueError,'FRESH_CROP_INVALID'):
            frame_facts(source,write_package(files,root),['xml-p1'])
