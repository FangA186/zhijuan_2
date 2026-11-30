"""Source text padding never grants acceptance or bypasses the final PDF gate."""
from contextlib import ExitStack
import hashlib
import unittest
from unittest.mock import patch, Mock
from services.reference_layout.native_manifest import digest
from services.workbench.native_generated import render_native_generated
from services.workbench.reference_layout_errors import LayoutRenderError


class NativeLineboxExportTests(unittest.TestCase):
    def setUp(self):
        capability = {'renderer_version': 'native-test'}
        self.manifest = {'manifest_digest': 'manifest', 'source_sha256': 'source',
                         'source_validation': capability}
        self.native = {'manifest': self.manifest,
            'semantic_profile': {'version': 2, 'digest': 'a' * 64, 'numbering_roles': {}, 'components': {}},
            'system_validation': {'status': 'DRAFT_ONLY_READY', 'manifest_digest': 'manifest',
                'source_validation_digest': digest(capability), 'renderer_version': 'native-test',
                'publication_approved': False}}
        self.job = {'spec_snapshot': {}}
        self.record = {'native_template': self.native}
        self.structure = {'version': 4}
        self.padding = {'version': 'native-source-lineboxes.v1', 'status': 'APPLIED'}

    def setup_boundaries(self, stack, *, errors=(), padding_error=None):
        stack.enter_context(patch('services.workbench.native_generated.render_native_public', return_value=b'raw-docx'))
        stack.enter_context(patch('services.workbench.native_generated.native_public_context', return_value={}))
        measured = stack.enter_context(patch('services.reference_layout.native_lineboxes.preserve_source_lineboxes',
            return_value=(b'adjusted-docx', self.padding), side_effect=padding_error))
        stack.enter_context(patch('services.reference_layout.native_baseline.student_source_package', return_value=b'student-source'))
        converter = stack.enter_context(patch('services.workbench.native_generated.docx_to_pdf',
            side_effect=lambda data: b'baseline-pdf' if data == b'student-source' else b'actual-pdf'))
        gate = stack.enter_context(patch('services.reference_layout.native_pdf_gate.validate_native_pdf',
            return_value={'status': 'FAIL' if errors else 'PASS', 'errors': list(errors), 'actual': [{}]}))
        stack.enter_context(patch('services.workbench.native_generated.PdfReader', return_value=Mock(pages=[object()])))
        return measured, converter, gate

    def test_measured_docx_is_checked_and_returned_as_unapproved_draft(self):
        with ExitStack() as stack:
            measured, converter, gate = self.setup_boundaries(stack)
            docx, pdf, report = render_native_generated(self.job, [], self.record, self.structure, b'original-source')
        measured.assert_called_once_with(b'original-source', b'raw-docx', self.manifest,
            structure_version=4, profile_digest='a' * 64)
        gate.assert_called_once_with(b'adjusted-docx', b'actual-pdf', b'baseline-pdf', fidelity_policy='exact_layout_v1')
        self.assertEqual(docx, b'adjusted-docx')
        self.assertEqual(pdf, b'actual-pdf')
        self.assertEqual(report['native_source_lineboxes'], self.padding)
        self.assertEqual(report['student_docx_sha256'], hashlib.sha256(docx).hexdigest())
        self.assertFalse(report['accepted'])
        self.assertEqual(report['status'], 'REVIEW')
        self.assertEqual(report['answer_validation'], 'NOT_RUN')

    def test_major_policy_reflows_but_keeps_final_gate_and_review(self):
        self.job['reference_layout_snapshot'] = {'fidelity_policy':'major_layout_v1'}
        with ExitStack() as stack:
            measured, _, gate = self.setup_boundaries(stack)
            stack.enter_context(patch('services.reference_layout.fidelity_policy.section_geometry', return_value=[]))
            docx, _, report = render_native_generated(self.job, [], self.record, self.structure, b'original-source')
        measured.assert_not_called()
        gate.assert_called_once_with(b'raw-docx', b'actual-pdf', b'baseline-pdf', fidelity_policy='major_layout_v1')
        self.assertEqual(docx, b'raw-docx')
        self.assertFalse(report['accepted'])
        self.assertIsNone(report['fidelity']['similarity_score'])

    def test_major_policy_never_tolerates_missing_image(self):
        self.job['reference_layout_snapshot'] = {'fidelity_policy':'major_layout_v1'}
        with ExitStack() as stack:
            self.setup_boundaries(stack, errors=['NATIVE_IMAGE_MISSING_IN_PDF'])
            stack.enter_context(patch('services.reference_layout.fidelity_policy.section_geometry', return_value=[]))
            with self.assertRaises(LayoutRenderError):
                render_native_generated(self.job, [], self.record, self.structure, b'original-source')

    def test_successful_padding_cannot_hide_page_count_or_missing_text_failure(self):
        for error in ('NATIVE_PAGE_COUNT_CHANGED', 'NATIVE_PUBLIC_TEXT_MISSING_IN_PDF'):
            with self.subTest(error=error), ExitStack() as stack:
                measured, _, gate = self.setup_boundaries(stack, errors=[error])
                with self.assertRaises(LayoutRenderError) as failure:
                    render_native_generated(self.job, [], self.record, self.structure, b'original-source')
                measured.assert_called_once()
                gate.assert_called_once()
                self.assertIn(error, failure.exception.fit_report['mechanical_pdf_validation']['errors'])
                self.assertEqual(failure.exception.fit_report['native_source_lineboxes'], self.padding)
                self.assertFalse(failure.exception.fit_report['accepted'])

    def test_invalid_measurement_fails_before_conversion_and_never_returns_artifacts(self):
        with ExitStack() as stack:
            _, converter, gate = self.setup_boundaries(stack, padding_error=ValueError('NATIVE_LINEBOX_PROBE_CHANGED_INK'))
            with self.assertRaisesRegex(ValueError, 'PROBE_CHANGED_INK'):
                render_native_generated(self.job, [], self.record, self.structure, b'original-source')
        converter.assert_not_called()
        gate.assert_not_called()


if __name__ == '__main__': unittest.main()
