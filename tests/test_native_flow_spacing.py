"""Measured whitespace may grow in exact twips without changing fonts or breaks."""
import unittest
from io import BytesIO
from docx import Document
from lxml import etree as ET
from services.reference_layout.native_linebox_probe import package
from services.reference_layout.native_model import NS,q
from services.reference_layout.native_flow_spacing import add_measured_after
from services.reference_layout.native_source_flow import _regions


class SourceWhitespaceTests(unittest.TestCase):
    def fixture(self):
        d=Document();d.add_paragraph('source');o=BytesIO();d.save(o)
        files,root=package(o.getvalue());return files,root.find('.//w:p',NS)

    def test_measured_fractional_line_restores_only_after_spacing(self):
        files,p=self.fixture();runs=ET.tostring(p.find('w:r',NS))
        result=add_measured_after(files,p,18.45)
        self.assertEqual(result['added_after_twips'],369)
        self.assertEqual(ET.tostring(p.find('w:r',NS)),runs)

    def test_negative_spacing_never_used_to_hide_overflow(self):
        files,p=self.fixture()
        with self.assertRaisesRegex(ValueError,'DELTA_INVALID'):add_measured_after(files,p,-1)

    def test_implicit_source_empty_break_is_retained_but_content_requires_binding(self):
        p=ET.fromstring(f'<w:p xmlns:w="{NS["w"]}"><w:r><w:br w:type="column"/></w:r></w:p>')
        self.assertEqual(_regions(['xml-p1'],{'entries':[]},{},{'xml-p1':p})[0]['paragraph_ids'],['xml-p1'])
        ET.SubElement(p.find('w:r',NS),q('t')).text='not permitted'
        with self.assertRaisesRegex(ValueError,'CONTENT_UNMAPPED'):
            _regions(['xml-p1'],{'entries':[]},{},{'xml-p1':p})
