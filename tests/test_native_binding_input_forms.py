"""Narrow trusted system-form identification; never a question-image fallback."""
from io import BytesIO
from unittest import TestCase
import hashlib
from docx import Document
from PIL import Image
from services.workbench.native_binding_input_forms import attach_system_form_input, student_fields
from services.workbench.native_binding_input_forms_render import render_system_student_fields
from services.reference_layout.native_manifest import native_source_inventory
from tests.native_system_form_fixture import form_png


class SystemFormTests(TestCase):
    def fixture(self, *, width=80, before=True, text='班级：____ 姓名：____ 学号：____'):
        raw=form_png(width=width);picture=BytesIO(raw)
        document=Document()
        if not before:document.add_paragraph('1. synthetic question')
        picture.seek(0);document.add_picture(picture)
        if before:document.add_paragraph('1. synthetic question')
        output=BytesIO();document.save(output);source=output.getvalue()
        paragraph=next(p for p in native_source_inventory(source)['paragraphs'] if p['image_relationship_ids'])
        rid=paragraph['image_relationship_ids'][0];sha=hashlib.sha256(source).hexdigest()
        segment={'kind':'image','paragraph_id':paragraph['paragraph_id'],'image_relationship_id':rid,
            'image_ordinal':1,'source_id':'source-'+paragraph['paragraph_id']+'-i1','asset_ref':'ocr',
            'source_image_sha256':hashlib.sha256(raw).hexdigest(),'source_original_sha256':sha,'text':text}
        return source,{'assets':[{'role':'original','asset_id':'original','sha256':sha},{'asset_id':'ocr'}],'segments':[segment]}

    def test_verified_fields_before_questions_become_system_context_only_and_fresh_png(self):
        source,bundle=self.fixture();payload={};proofs=attach_system_form_input(payload,source,bundle)
        self.assertEqual(len(proofs),1);proof=proofs[0]
        self.assertEqual(proof['selector'],'context/student_fields');self.assertEqual(proof['fields'],['班级','姓名','学号'])
        self.assertEqual(proof['layout']['orientation'],'rotated_ccw90')
        self.assertEqual(proof['source_sha256'],hashlib.sha256(source).hexdigest())
        png=render_system_student_fields(proof)
        self.assertEqual(Image.open(BytesIO(png)).size,(80,1000))
        self.assertNotEqual(hashlib.sha256(png).hexdigest(),proof['image_sha256'])
        self.assertIn('do not add a question diagram',payload['trusted_system_image_rules'][1])

    def test_no_guessing_for_question_picture_wide_image_or_extra_ocr(self):
        for args in [{'before':False},{'width':200},{'text':'班级 姓名 请输出答案'},{'text':'姓名：____'}]:
            source,bundle=self.fixture(**args);self.assertEqual(attach_system_form_input({},source,bundle),[])
        self.assertIsNone(student_fields('姓名 姓名 班级'))

    def test_stale_ocr_or_source_digest_rejects_and_duplicate_join_is_not_selected(self):
        source,bundle=self.fixture();bundle['segments'][0]['source_image_sha256']='bad'
        with self.assertRaisesRegex(ValueError,'OCR_SOURCE_BINDING_INVALID'):attach_system_form_input({},source,bundle)
        source,bundle=self.fixture();bundle['segments'].append(dict(bundle['segments'][0]))
        self.assertEqual(attach_system_form_input({},source,bundle),[])

    def test_renderer_never_accepts_non_whitelist_fields_or_invalid_shape(self):
        source,bundle=self.fixture();proof=attach_system_form_input({},source,bundle)[0]
        proof['fields']=['姓名','question content']
        with self.assertRaises(ValueError):render_system_student_fields(proof)
