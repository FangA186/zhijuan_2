"""Only source-validated compatibility alternatives count once; ordinary text never does."""
import unittest
from services.reference_layout.native_pdf_gate import validate_native_pdf
from services.reference_layout.native_textbox_policy import MC
from services.reference_layout.native_model import NS
from tests.native_textbox_fixtures import textbox_source, mutate
from tests.test_native_pdf_gate import pdf
from tests.test_native_public_renderer import source
from services.workbench.native_file_retry import file_retry_fields


class TextboxPdfExpectationTests(unittest.TestCase):
    def test_verified_choice_fallback_counts_once_without_modifying_package(self):
        raw = textbox_source(holder_text=''); before = bytes(raw)
        actual = pdf(text='OLD_PRIVATE_LABEL')
        self.assertEqual(validate_native_pdf(raw, actual, actual)['status'], 'PASS')
        self.assertEqual(raw, before)

    def test_missing_canonical_text_and_normal_duplicates_still_fail(self):
        actual = pdf(text='OLD_PRIVATE_LABEL')
        self.assertIn('NATIVE_PUBLIC_TEXT_MISSING_IN_PDF', validate_native_pdf(
            source('OLD_PRIVATE_LABEL OLD_PRIVATE_LABEL'), actual, actual)['errors'])
        self.assertIn('NATIVE_PUBLIC_TEXT_MISSING_IN_PDF', validate_native_pdf(
            textbox_source(holder_text=''), pdf(text='OLD'), actual)['errors'])

    def test_mismatched_fallback_never_receives_dedup_authority(self):
        def change(root):
            fallback = root.find('.//{'+MC+'}Fallback')
            fallback.find('.//w:t', NS).text = 'DIFFERENT'
        bad = mutate(textbox_source(holder_text=''), change)
        with self.assertRaises(ValueError): validate_native_pdf(bad, pdf(), pdf())

    def test_local_file_retry_requires_complete_native_student_job(self):
        job = {'job_id': 'j', 'status': 'COMPLETED', 'generation_mode': 'student_only',
               'reference_layout_snapshot': {'mode': 'native'}}
        state = {'workflow': {'stage': 'failed', 'failed_stage': 'rendering', 'generation_job_id': 'j'}}
        self.assertTrue(file_retry_fields(job, state)['generation_file_retry']['eligible'])
        for patch in ({'status': 'RUNNING'}, {'status': 'RECONCILING'}, {'generation_mode': 'full'},
                      {'reference_layout_snapshot': {'mode': 'reference'}}):
            with self.subTest(patch=patch): self.assertEqual(file_retry_fields({**job, **patch}, state), {})


if __name__ == '__main__': unittest.main()
