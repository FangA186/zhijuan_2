from dataclasses import replace
from io import BytesIO
import base64
import hashlib
import json
import unittest
from unittest.mock import Mock, patch

from docx import Document
from PIL import Image
from reference_code.adapter_contract import RunRequest
from services.hermes_adapter.run_request import build_run_body
from services.workbench.native_vision_inputs import parser_vision_inputs


def fixture():
    document = Document()
    for color in ('red', 'blue'):
        image = BytesIO(); Image.new('RGB', (20, 10), color).save(image, format='PNG')
        document.add_paragraph().add_run().add_picture(BytesIO(image.getvalue()))
    output = BytesIO(); document.save(output)
    return output.getvalue()


def request(images):
    return RunRequest('workbench-structure-fixture', 'custom:totokens', 'gpt-5.6-sol',
        'template_structure_parser', {'input': {'template_id': 'fixture'}},
        'template_structure_v1', '', '', 1, '', 'isolated-parser', vision_inputs=images)


class ParserVisionTests(unittest.TestCase):
    def test_repair_only_receives_source_images_in_proven_scope(self):
        with patch('services.workbench.native_vision_inputs.native_source', return_value=fixture()):
            all_images = parser_vision_inputs({}, {})
            selected = parser_vision_inputs({}, {'repair_attempt': 1,
                'repair_plan': {'image_stem_repairs': {'xml-p1': {}}}})
        self.assertEqual(len(all_images), 2)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]['paragraph_id'], 'xml-p1')
        self.assertEqual(hashlib.sha256(base64.b64decode(selected[0]['data_base64'])).hexdigest(), selected[0]['sha256'])

    def test_native_runs_body_contains_real_image_parts_not_base64_prose(self):
        with patch('services.workbench.native_vision_inputs.native_source', return_value=fixture()):
            images = parser_vision_inputs({}, {})
        original = request(images)
        from services.hermes_adapter.adapter import HermesDeepSeekAdapter
        transport = Mock(base_url='http://author', api_key='test')
        adapter = HermesDeepSeekAdapter(transport=transport)
        parser = Mock(base_url='http://parser', api_key='test')
        adapter._template_parser_transport = parser
        adapter._solver_transport = Mock(base_url='http://solver')
        adapter.run_stage(original)
        dispatched = parser.run_stage.call_args.args[0]
        body = build_run_body(dispatched)
        self.assertEqual(body['input'][0]['role'], 'user')
        blocks = body['input'][0]['content']
        actual = [part['image_url']['url'] for part in blocks if part['type'] == 'image_url']
        self.assertEqual(len(actual), 2)
        self.assertEqual(actual[0], 'data:image/png;base64,' + images[0]['data_base64'])
        self.assertNotIn(images[0]['data_base64'], blocks[0]['text'])
        self.assertNotIn(images[0]['data_base64'], repr(dispatched))
        self.assertIn('Role: template_structure_parser.', body['instructions'])

    def test_private_images_cannot_enter_student_solver_or_other_roles(self):
        with patch('services.workbench.native_vision_inputs.native_source', return_value=fixture()):
            images = parser_vision_inputs({}, {})
        for role in ('student_author', 'author', 'solver', 'reviewer', 'planner'):
            with self.assertRaisesRegex(ValueError, 'ROLE_FORBIDDEN'):
                build_run_body(replace(request(images), role=role))

    def test_tamper_duplicate_and_remote_reference_fail_before_network(self):
        with patch('services.workbench.native_vision_inputs.native_source', return_value=fixture()):
            image = parser_vision_inputs({}, {})[0]
        for changed in ({**image, 'sha256': 'wrong'}, {**image, 'media_type': 'image/jpeg'},
                {**image, 'url': 'https://untrusted.invalid/image.png'}):
            with self.assertRaises(ValueError): build_run_body(request((changed,)))
        with self.assertRaisesRegex(ValueError, 'DUPLICATE'):
            build_run_body(request((image, image)))

    def test_budget_preserves_native_responses_image_parts(self):
        from tools.live_budget_responses import prepare_request
        image_url = 'data:image/png;base64,fixture'
        body = {'instructions': 'Role: template_structure_parser.\nRun-Ref: fixture',
            'input': [{'role': 'user', 'content': [{'type': 'input_image', 'image_url': image_url}]}]}
        output = prepare_request(body)
        self.assertEqual(output['input'], body['input'])
        self.assertFalse(output['store'])
