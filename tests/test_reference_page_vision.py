import base64
import copy
import hashlib
import io
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace

from PIL import Image
from docx import Document
from services.workbench.reference_page_vision import page_inputs, validate_readings
from services.workbench.structure_runtime import TemplateStructureRuntime
from tools.scoped_output_schema import schema_for_input


def fixture(word=False):
    buf = io.BytesIO()
    Image.new('RGB', (80, 50), 'white').save(buf, 'PNG')
    png = buf.getvalue()
    raw = b'%PDF-synthetic'
    media = 'application/pdf'
    if word:
        doc = Document()
        doc.add_paragraph('正文')
        doc.add_picture(io.BytesIO(png))
        out = io.BytesIO()
        doc.save(out)
        raw, media = out.getvalue(), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    assets = [
        {'asset_id': 'src', 'role': 'original', 'filename': 'test.docx' if word else 'test.pdf',
         'media_type': media, 'storage_key': 'raw', 'sha256': hashlib.sha256(raw).hexdigest()},
        {'asset_id': 'img', 'role': 'page_preview', 'media_type': 'image/png',
         'storage_key': 'png', 'sha256': hashlib.sha256(png).hexdigest()}]
    bundle = {'assets': assets, 'pages': [{'asset_id': 'src', 'page': 1, 'preview_asset_id': 'img'}],
              'segments': [{'source_id': 't1', 'page': 1, 'kind': 'text', 'text': '正文', 'bbox': [0,0,.5,.5]}]}
    store = SimpleNamespace(read=lambda key: {'raw': raw, 'png': png}[key])
    return bundle, store


class ReferenceVisionTests(TestCase):
    def test_pdf_and_word_send_actual_page_bytes(self):
        for word in [False, True]:
            bundle, store = fixture(word)
            images, refs = page_inputs(bundle, store=store)
            self.assertEqual(base64.b64decode(images[0]['data_base64']), store.read('png'))
            self.assertEqual(refs[0]['page'], 1)

    def test_missing_foreign_or_changed_page_is_rejected(self):
        for mode in ['missing', 'foreign', 'changed']:
            bundle, store = fixture()
            if mode == 'missing':
                bundle['pages'] = []
            elif mode == 'foreign':
                bundle['pages'][0]['asset_id'] = 'other-file'
            else:
                bundle['assets'][1]['sha256'] = '0' * 64
            with self.assertRaises(ValueError):
                page_inputs(bundle, store=store)

    def test_supplementary_images_never_enter_reference_input(self):
        bundle, store = fixture()
        bundle['supplementary'] = {'groups': [{'assets': [{'asset_id': 'secret'}]}]}
        self.assertEqual(len(page_inputs(bundle, store=store)[0]), 1)

    def test_normal_runtime_sends_images_and_wire_coverage(self):
        bundle, store = fixture()
        job = {'template_id': 't', 'job_id': 'j', 'deadline_utc': '2099-01-01T00:00:00Z'}
        with patch('services.workbench.reference_page_vision.TemplateFileStore', return_value=store):
            request = TemplateStructureRuntime(adapter=object())._request(job, bundle)
        self.assertEqual(len(request.vision_inputs), 1)
        context = request.input_payload['input']
        self.assertEqual(context['source_segments'][0]['bbox'], [0,0,.5,.5])
        schema = schema_for_input(request.role, context)
        self.assertIn('visual_readings', schema['required'])

    def test_readings_must_cover_all_pages_and_bind_real_questions(self):
        context = {'reference_page_images': [{'source_id': 'p1', 'page': 1}]}
        payload = {'sections': [{'questions': [{'id': 'q1', 'source_pages': [1]}]}],
                   'unresolved': [], 'visual_readings': [
                       {'source_id': 'p1', 'status': 'read', 'question_ids': ['q1']}]}
        self.assertNotIn('visual_readings', validate_readings(payload, context))
        for mutate in [lambda p: p.update(visual_readings=[]),
                       lambda p: p['visual_readings'][0].update(question_ids=['q2']),
                       lambda p: p['sections'][0]['questions'][0].update(source_pages=[2])]:
            value = copy.deepcopy(payload)
            mutate(value)
            with self.assertRaises(ValueError):
                validate_readings(value, context)
        payload['visual_readings'][0]['status'] = 'ambiguous'
        self.assertIn('pages.1.visual', str(validate_readings(payload, context)['unresolved']))
