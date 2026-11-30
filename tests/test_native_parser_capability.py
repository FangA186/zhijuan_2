"""Offline capability routing, without source wording or model calls."""
from io import BytesIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

from docx import Document
from PIL import Image
from lxml import etree as ET

from services.workbench.native_parser_capability import source_native_capability
from services.workbench.structure_runtime import TemplateStructureRuntime


class NativeParserCapabilityTests(TestCase):
    def source(self, count=1, legacy=False, external=False, broken=False, unsupported=False):
        doc = Document(); doc.add_paragraph('synthetic public structure')
        image = BytesIO(); Image.new('RGB', (8, 8)).save(image, 'PNG')
        for _ in range(count): image.seek(0); doc.add_picture(image)
        data = BytesIO(); doc.save(data)
        with ZipFile(BytesIO(data.getvalue())) as archive:
            entries = {name: archive.read(name) for name in archive.namelist()}
        if legacy:
            root = ET.fromstring(entries['word/document.xml'])
            body = root.find('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}body')
            pict = ET.SubElement(body[0], '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pict')
            node = ET.SubElement(pict, '{urn:schemas-microsoft-com:vml}imagedata')
            node.set('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id', 'rId9')
            entries['word/document.xml'] = ET.tostring(root)
        rel = ET.fromstring(entries['word/_rels/document.xml.rels'])
        target = next((item for item in rel if item.get('Id') == 'rId9'), None)
        if external: target.set('TargetMode', 'External')
        if broken: target.set('Target', 'media/missing.png')
        if unsupported: entries['word/media/image1.png'] = b'unsupported vector bytes'
        entries['word/_rels/document.xml.rels'] = ET.tostring(rel)
        output = BytesIO()
        with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
            for name, value in entries.items(): archive.writestr(name, value)
        return output.getvalue()

    def test_small_supported_images_keep_original_path(self):
        report = source_native_capability(self.source())
        self.assertEqual(report['mode'], 'SUPPORTED')
        self.assertEqual(report['status'], 'REVIEW')
        self.assertEqual(report['image_understanding'], 'NOT_ASSESSED')
        self.assertEqual(report['unique_image_relationships'], 1)

    def test_legacy_count_format_are_explicit_structure_only_not_partial_vision(self):
        for source, code in [(self.source(13), 'NATIVE_VISION_TOO_MANY_IMAGES'),
                (self.source(legacy=True), 'NATIVE_SOURCE_OBJECT_UNSUPPORTED'),
                (self.source(unsupported=True), 'NATIVE_VISION_UNSUPPORTED_IMAGE')]:
            report = source_native_capability(source)
            self.assertEqual(report['mode'], 'STRUCTURE_ONLY')
            self.assertIn(code, report['reasons'])
            self.assertFalse(report['native_binding_supported'])
            self.assertEqual(report['image_understanding'], 'NOT_COMPLETE')
        legacy = source_native_capability(self.source(legacy=True))
        self.assertEqual(legacy['legacy_image_anchors'], 1)
        self.assertEqual(legacy['unique_image_relationships'], 1)

    def test_untrusted_missing_external_and_corrupt_source_fail_closed(self):
        for source in [self.source(external=True), self.source(broken=True), b'not a ZIP']:
            with self.assertRaises(Exception): source_native_capability(source)

    def test_request_preserves_all_segments_skips_all_vision_and_never_clears_result(self):
        source = self.source(13)
        bundle = {'segments': [{'source_id': str(i), 'kind': 'image', 'text': 'synthetic'} for i in range(15)]}
        job = {'job_id': 'synthetic', 'template_id': 't', 'deadline_utc': '2099-01-01T00:00:00Z'}
        with patch('services.workbench.native_template_workflow.native_source', return_value=source), \
             patch('services.workbench.native_template_workflow.parser_native_input') as native, \
             patch('services.workbench.native_vision_inputs.parser_vision_inputs') as vision:
            request = TemplateStructureRuntime(SimpleNamespace())._request(job, bundle)
        data = request.input_payload['input']
        self.assertEqual(len(data['source_segments']), 15)
        self.assertEqual(request.vision_inputs, ())
        self.assertEqual(data['private_image_inputs'], [])
        self.assertEqual(data['native_capability']['mode'], 'STRUCTURE_ONLY')
        self.assertIsNone(data['native_structure_only']['native_binding_proposal'])
        native.assert_not_called(); vision.assert_not_called()

    def test_supported_request_still_uses_original_native_and_vision(self):
        job = {'job_id': 'synthetic', 'template_id': 't', 'deadline_utc': '2099-01-01T00:00:00Z'}
        with patch('services.workbench.native_template_workflow.native_source', return_value=self.source()), \
             patch('services.workbench.native_template_workflow.parser_native_input', return_value={'safe': True}) as native, \
             patch('services.workbench.native_vision_inputs.parser_vision_inputs', return_value=()) as vision:
            request = TemplateStructureRuntime(SimpleNamespace())._request(job, {'segments': []})
        self.assertEqual(request.input_payload['input']['native_source_inventory'], {'safe': True})
        native.assert_called_once(); vision.assert_called_once()

    def test_original_compiler_still_rejects_legacy_nonnull_bindings(self):
        from services.reference_layout.native_manifest import source_tree, compile_native_manifest
        source = self.source(legacy=True)
        _, paragraphs = source_tree(source)
        bindings = [{'paragraph_id': key, 'action': 'exclude'} for key in paragraphs]
        with self.assertRaisesRegex(ValueError, 'NATIVE_TEXTBOX_XML_UNSUPPORTED'):
            compile_native_manifest(source, {}, bindings)

    def test_invalid_xml_never_downgrades_to_structure_only(self):
        source = self.source()
        with ZipFile(BytesIO(source)) as archive:
            entries = {name: archive.read(name) for name in archive.namelist()}
        output = BytesIO()
        with ZipFile(output, 'w') as archive:
            for name, data in entries.items():
                archive.writestr(name, b'<broken' if name == 'word/document.xml' else data)
        with self.assertRaises(ET.XMLSyntaxError): source_native_capability(output.getvalue())

    def test_versioned_report_and_no_relationships_empty_word_compatibility(self):
        for count in (0, 1):
            source = self.source(count)
            output = BytesIO()
            with ZipFile(BytesIO(source)) as package, ZipFile(output, 'w') as target:
                for name in package.namelist():
                    if name != 'word/_rels/document.xml.rels': target.writestr(name, package.read(name))
            if count:
                with self.assertRaisesRegex(ValueError, 'NATIVE_CAPABILITY_UNTRUSTED_RELATION'):
                    source_native_capability(output.getvalue())
            else:
                report = source_native_capability(output.getvalue())
                self.assertEqual(report['mode'], 'SUPPORTED')
                self.assertEqual(report['schema_version'], 1)
                self.assertEqual(report['validator'], 'native-parser-capability.v1')
        report = source_native_capability(None)
        self.assertEqual(report['schema_version'], 1)
        self.assertEqual(report['validator'], 'native-parser-capability.v1')
