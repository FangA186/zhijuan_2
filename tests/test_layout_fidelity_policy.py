import unittest
from io import BytesIO
from docx import Document
from docx.shared import Mm
from services.reference_layout.fidelity_policy import MAJOR, STRICT, page_count_allowed, section_geometry, identity
from services.reference_layout.native_pdf_gate import validate_native_pdf
from services.api.routes.workbench_layout_models import LockRequest
from tests.test_native_pdf_gate import source, pdf


class FidelityTests(unittest.TestCase):
    def test_small_pagination_change_allowed_without_changing_historical_contract(self):
        args = (source('Public question'), pdf(pages=2), pdf())
        self.assertIn('NATIVE_PAGE_COUNT_CHANGED', validate_native_pdf(*args)['errors'])
        self.assertEqual(validate_native_pdf(*args, fidelity_policy=MAJOR)['status'], 'PASS')
        self.assertFalse(page_count_allowed(1, 4, MAJOR))
        self.assertFalse(page_count_allowed(15, 18, MAJOR))
        self.assertTrue(page_count_allowed(15, 17, MAJOR))

    def test_no_tolerance_for_missing_text_paper_change_or_clipping(self):
        for actual, code in [(pdf(text='Public'), 'NATIVE_PUBLIC_TEXT_MISSING_IN_PDF'),
                             (pdf(width=600), 'NATIVE_PAGE_SIZE_CHANGED'),
                             (pdf(image_x=590), 'NATIVE_IMAGE_OUT_OF_PAGE')]:
            self.assertIn(code, validate_native_pdf(source('Public question'), actual, pdf(), fidelity_policy=MAJOR)['errors'])

    def test_missing_image_still_fails_in_major_policy(self):
        from PIL import Image
        doc = Document(); doc.add_paragraph('Public question')
        picture = BytesIO(); Image.new('RGB', (2, 2), 'red').save(picture, format='PNG'); picture.seek(0)
        doc.add_picture(picture); output = BytesIO(); doc.save(output)
        self.assertIn('NATIVE_IMAGE_MISSING_IN_PDF', validate_native_pdf(output.getvalue(), pdf(), pdf(), fidelity_policy=MAJOR)['errors'])

    def test_geometry_signature_ignores_content_but_detects_paper_change(self):
        doc = Document(); doc.add_paragraph('one'); a = BytesIO(); doc.save(a)
        doc.add_paragraph('two'); b = BytesIO(); doc.save(b)
        self.assertEqual(section_geometry(a.getvalue()), section_geometry(b.getvalue()))
        doc.sections[0].page_width = Mm(420); c = BytesIO(); doc.save(c)
        self.assertNotEqual(section_geometry(a.getvalue()), section_geometry(c.getvalue()))

    def test_new_lock_defaults_major_and_unknown_policy_rejected(self):
        values = dict(target_version=1, source_sha256='a'*64, version=1, layout_hash='b'*64)
        self.assertEqual(LockRequest(**values).fidelity_policy, MAJOR)
        self.assertEqual(LockRequest(**values, fidelity_policy=STRICT).fidelity_policy, STRICT)
        with self.assertRaises(ValueError): LockRequest(**values, fidelity_policy='ignore_everything')
        self.assertEqual(identity({'mode':'native','fidelity_policy':MAJOR}), {'mode':'native'})

    def test_reference_region_accepts_small_font_change_but_not_missing_content(self):
        from services.workbench.reference_layout_pdf_check import verify_pdf_layout
        layout = [{'page':1,'page_size_pt':{'width':595,'height':842},'elements':[
            {'role':'question','type':'text','bbox':{'x':20,'y':65,'width':200,'height':45},
             'style':{'font_size_pt':11}}]}]
        self.assertTrue(verify_pdf_layout(pdf(), layout, [['Public question']])[1])
        self.assertEqual(verify_pdf_layout(pdf(), layout, [['Public question']], fidelity_policy=MAJOR)[1], [])
        self.assertTrue(verify_pdf_layout(pdf(), layout, [['Missing text']], fidelity_policy=MAJOR)[1])
