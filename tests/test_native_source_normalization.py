"""Offline normalization anchor/provenance checks; no OLE execution."""
from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib

from docx import Document
from PIL import Image
from lxml import etree as ET

from services.reference_layout.native_model import NS, q
from services.reference_layout.native_source_normalization import normalize_native_source
from services.reference_layout.native_source_normalization_shapes import V, O


class NativeSourceNormalizationTests(TestCase):
    def fixture(self, *, floating=False, missing=False):
        image = BytesIO(); Image.new('RGB', (30, 10), 'white').save(image, 'PNG'); image.seek(0)
        doc = Document(); paragraph = doc.add_paragraph('before'); paragraph.add_run().add_picture(image)
        paragraph.add_run('after'); data = BytesIO(); doc.save(data)
        with ZipFile(BytesIO(data.getvalue())) as package: entries = {n: package.read(n) for n in package.namelist()}
        root = ET.fromstring(entries['word/document.xml']); drawing = root.find('.//' + q('drawing'))
        rid = drawing.xpath('.//a:blip/@r:embed', namespaces=NS)[0]
        obj = ET.Element(q('object'))
        shape = ET.SubElement(obj, '{%s}shape' % V, id='shape1', style=('position:absolute;' if floating else '') + 'width:30pt;height:10pt')
        if not missing: ET.SubElement(shape, '{%s}imagedata' % V, {'{%s}id' % NS['r']: rid})
        ET.SubElement(obj, '{%s}OLEObject' % O, {'Type': 'Embed', 'ProgID': 'Equation.DSMT4',
            'DrawAspect': 'Content', 'ShapeID': 'shape1', '{%s}id' % NS['r']: 'ole1'})
        drawing.getparent().replace(drawing, obj)
        rels = ET.fromstring(entries['word/_rels/document.xml.rels'])
        ET.SubElement(rels, '{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',
            Id='ole1', Type='http://schemas.openxmlformats.org/officeDocument/2006/relationships/oleObject', Target='embeddings/object.bin')
        entries.update({'word/document.xml': ET.tostring(root), 'word/_rels/document.xml.rels': ET.tostring(rels),
            'word/embeddings/object.bin': b'inert-synthetic-ole'})
        output = BytesIO()
        with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
            for name, value in entries.items(): archive.writestr(name, value)
        return output.getvalue()

    def test_preview_replaces_same_run_and_preserves_paragraph_text_with_dual_hash(self):
        source = self.fixture(); normalized, report = normalize_native_source(source)
        self.assertEqual(report['original_sha256'], hashlib.sha256(source).hexdigest())
        self.assertEqual(report['normalized_sha256'], hashlib.sha256(normalized).hexdigest())
        self.assertFalse(report['accepted']); self.assertTrue(report['paragraph_ids_and_text_preserved'])
        self.assertEqual(report['objects'][0]['paragraph_id'], 'xml-p1')
        self.assertEqual(report['objects'][0]['run_index'], 2)
        self.assertEqual(report['objects'][0]['extent_emu'], [381000, 127000])
        self.assertFalse(report['objects'][0]['ole_executed'])
        with ZipFile(BytesIO(normalized)) as package:
            root = ET.fromstring(package.read('word/document.xml'))
            self.assertFalse(root.findall('.//' + q('object')))
            self.assertEqual(''.join(root.xpath('//w:t/text()', namespaces=NS)), 'beforeafter')
            self.assertNotIn('word/embeddings/object.bin', package.namelist())

    def test_missing_preview_and_unmapped_float_geometry_reject_without_artifact(self):
        for source in (self.fixture(missing=True), self.fixture(floating=True)):
            with self.assertRaises(ValueError): normalize_native_source(source)

    def test_textbox_editing_cache_removed_but_paragraph_and_visual_properties_remain(self):
        source = self.fixture()
        with ZipFile(BytesIO(source)) as package: entries = {n: package.read(n) for n in package.namelist()}
        root = ET.fromstring(entries['word/document.xml']); run = root.find('.//' + q('r'))
        pict = ET.SubElement(run, q('pict'))
        shape = ET.SubElement(pict, '{%s}shape' % V, id='textbox', style='width:20pt;height:10pt')
        shape.set('{%s}gfxdata' % O, 'private-inert-editing-cache')
        box = ET.SubElement(shape, '{%s}textbox' % V)
        content = ET.SubElement(box, q('txbxContent')); paragraph = ET.SubElement(content, q('p'))
        ET.SubElement(ET.SubElement(paragraph, q('r')), q('t')).text = 'synthetic heading'
        entries['word/document.xml'] = ET.tostring(root)
        output = BytesIO()
        with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
            for name, raw in entries.items(): archive.writestr(name, raw)
        normalized, report = normalize_native_source(output.getvalue())
        self.assertTrue(report['preserved_textboxes'][0]['removed_editing_cache_sha256'])
        self.assertTrue(report['paragraph_ids_and_text_preserved'])
        with ZipFile(BytesIO(normalized)) as archive:
            actual = ET.fromstring(archive.read('word/document.xml'))
            self.assertFalse(actual.xpath('//@o:gfxdata', namespaces={'o': O}))
            self.assertEqual(actual.find('.//{%s}shape' % V).get('style'), 'width:20pt;height:10pt')
        shape.set('{%s}unknownEmbeddedData' % O, 'reject')
        from services.reference_layout.native_source_normalization_shapes import preserved_textboxes
        with self.assertRaisesRegex(ValueError, 'ATTRIBUTE_UNSUPPORTED'): preserved_textboxes(root)
