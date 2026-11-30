"""Native draft system admission cannot impersonate teacher layout approval."""
import unittest
from io import BytesIO
from unittest.mock import patch
from pypdf import PdfWriter
from tests.test_native_public_renderer import source, question
from services.reference_layout.native_manifest import compile_native_manifest, digest
from services.workbench.native_generated import render_native_generated


class NativeGeneratedTests(unittest.TestCase):
    def setUp(self):
        self.source = source('旧题')
        self.structure = {'version': 1}
        manifest = compile_native_manifest(self.source, self.structure, [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0']}])
        capability = manifest['source_validation']
        self.record = {'native_template': {'manifest': manifest, 'system_validation': {
            'status': 'DRAFT_ONLY_READY', 'manifest_digest': manifest['manifest_digest'],
            'source_validation_digest': digest(capability),
            'renderer_version': capability['renderer_version'], 'publication_approved': False}}}
        self.job = {'spec_snapshot': {}}
        self.rows = [{'candidate': {'public': question()}}]

    def test_empty_converted_pdf_cannot_be_delivered_as_review(self):
        pdf = PdfWriter()
        pdf.add_blank_page(width=595, height=842)
        output = BytesIO()
        pdf.write(output)
        from services.workbench.reference_layout_errors import LayoutRenderError
        with patch('services.workbench.native_generated.docx_to_pdf', return_value=output.getvalue()):
            with self.assertRaises(LayoutRenderError) as caught:
                render_native_generated(self.job, self.rows,
                    self.record, self.structure, self.source)
        codes = [issue['code'] for issue in caught.exception.fit_report['issues']]
        self.assertIn('NATIVE_EMPTY_PAGE', codes)
        self.assertIn('NATIVE_PUBLIC_TEXT_MISSING_IN_PDF', codes)

    def test_current_report_records_structure_and_semantic_profile_binding(self):
        pdf = PdfWriter()
        pdf.add_blank_page(width=595, height=842)
        output = BytesIO(); pdf.write(output)
        native = self.record['native_template']
        native['semantic_profile'] = {'version': 2, 'digest': 'a' * 64}
        with patch('services.workbench.native_generated.docx_to_pdf', return_value=output.getvalue()), \
             patch('services.reference_layout.native_pdf_gate.validate_native_pdf', return_value={'status': 'PASS'}), \
             patch('services.reference_layout.native_lineboxes.preserve_source_lineboxes',
                   side_effect=lambda source, docx, manifest, **kwargs: (docx, {'fixture_only': True})):
            _, _, report = render_native_generated(self.job, self.rows, self.record, self.structure, self.source)
        self.assertEqual(report['structure_version'], self.structure['version'])
        self.assertEqual(report['semantic_profile_digest'], 'a' * 64)
        self.assertEqual(report['manifest_digest'], native['manifest']['manifest_digest'])
        self.assertFalse(report['accepted'])

    def test_changed_capability_and_teacher_lock_cannot_admit(self):
        validation = self.record['native_template']['system_validation']
        for key, value in [('status', 'LOCKED'), ('source_validation_digest', 'changed'),
                           ('renderer_version', 'other'), ('publication_approved', True)]:
            original = validation[key]
            validation[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                render_native_generated(self.job, self.rows, self.record, self.structure, self.source)
            validation[key] = original
