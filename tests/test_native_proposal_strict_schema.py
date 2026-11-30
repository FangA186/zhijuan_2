"""The actual provider envelope must preserve native semantic proposal fields."""
import copy
import unittest
from unittest.mock import Mock, patch

import jsonschema

from services.workbench.native_proposal import internal_proposal, strict_proposal
from services.workbench.native_template_workflow import compile_proposal
from tests.test_native_template_workflow import fixture
from tools.deepseek_json_contract import output_schema, prepare_strict_request


def structure_payload(proposal):
    return {'schema_version': 1, 'template_id': 't1', 'version': 1,
        'header': {'title': '测试', 'total_score_x100': 100, 'duration_minutes': 20,
            'student_fields': [], 'source_region': None},
        'layout': {'paper_size': None, 'columns': None, 'font_size_pt': None},
        'sections': [{'id': 'sec1', 'title': '测试大题', 'score_x100': 100,
            'questions': [{'id': 'q1', 'number_label': '1', 'kind': 'short_answer',
                'score_x100': 100, 'source_pages': [1], 'material_group_id': None,
                'answer_space': {'lines': None, 'height_mm': None}, 'children': []}]}],
        'material_groups': [], 'unresolved': [], 'native_binding_proposal': proposal}


def provider_proposal():
    _, _, _, proposal = fixture()
    proposal = strict_proposal(proposal)
    proposal['student_section_id'] = None
    for binding in proposal['bindings']:
        binding['answer_space_for'] = None
    return proposal


class NativeProposalStrictSchemaTests(unittest.TestCase):
    def setUp(self):
        request = prepare_strict_request({'model': 'deepseek-v4-pro',
            'messages': [{'role': 'system', 'content': 'Role: template_structure_parser.'}]})
        self.schema = request['tools'][0]['function']['parameters']
        jsonschema.Draft202012Validator.check_schema(self.schema)
        self.validator = jsonschema.Draft202012Validator(self.schema)

    def test_final_provider_schema_preserves_all_native_arrays_and_resolves_refs(self):
        proposal = provider_proposal()
        proposal['bindings'][0]['images'] = [
            {'relationship_id': 'rId9', 'selector': 'q1/prompt/1'}]
        for kind, shape in [('pinyin', {'syllable_count': 2, 'blank_count': 2}),
                ('dialogue', {'speaker_count': 2}),
                ('mind_map', {'node_count': 3, 'blank_node_count': 1, 'edges': [[0, 1], [1, 2]]})]:
            with self.subTest(kind=kind):
                proposal['asset_semantics'] = [{'selector': 'q1/prompt/1',
                    'diagram_kind': kind, 'diagram_shape': shape}]
                self.validator.validate(structure_payload(proposal))
                internal = internal_proposal(proposal)
                self.assertEqual(internal['bindings'][0]['images'], {'rId9': 'q1/prompt/1'})
                self.assertEqual(internal['asset_semantics']['q1/prompt/1']['diagram_shape'], shape)
                self.assertEqual(strict_proposal(internal), proposal)
        def visit(node):
            if isinstance(node, dict):
                if '$ref' in node:
                    target = self.schema
                    for part in node['$ref'].removeprefix('#/').split('/'):
                        target = target[part]
                    self.assertIsInstance(target, dict)
                for value in node.values(): visit(value)
            elif isinstance(node, list):
                for value in node: visit(value)
        visit(self.schema)
        self.assertEqual(self.schema, output_schema('template_structure_parser'))

    def test_provider_rejects_dynamic_maps_and_private_answer_fields(self):
        for field, replacement in [('asset_semantics', {}), ('answers', [])]:
            payload = structure_payload(provider_proposal())
            payload['native_binding_proposal'][field] = replacement
            self.assertFalse(self.validator.is_valid(payload))
        payload = structure_payload(provider_proposal())
        payload['native_binding_proposal']['bindings'][0]['images'] = {'rId9': 'q1/prompt/0'}
        self.assertFalse(self.validator.is_valid(payload))
        self.validator.validate(structure_payload(None))

    def test_array_and_historical_dict_compile_to_same_draft_only_record(self):
        source, bundle, structure, legacy = fixture()
        proposal = strict_proposal(legacy)
        with patch('services.workbench.native_template_workflow.TemplateFileStore',
                return_value=Mock(read=Mock(return_value=source))):
            old = compile_proposal(bundle, structure, legacy)
            new = compile_proposal(bundle, structure, proposal)
        self.assertEqual(old, new)
        self.assertEqual(new['system_validation']['status'], 'DRAFT_ONLY_READY')
        self.assertFalse(new['system_validation']['publication_approved'])

    def test_duplicates_cannot_silently_overwrite_semantics_or_relationships(self):
        proposal = provider_proposal()
        image = {'relationship_id': 'rId9', 'selector': 'q1/prompt/0'}
        proposal['bindings'][0]['images'] = [image, copy.deepcopy(image)]
        with self.assertRaisesRegex(ValueError, 'NATIVE_IMAGE_BINDING_DUPLICATE'):
            internal_proposal(proposal)
        proposal['bindings'][0]['images'] = [image]
        item = {'selector': 'q1/prompt/0', 'diagram_kind': 'dialogue',
            'diagram_shape': {'speaker_count': 2}}
        proposal['asset_semantics'] = [item, copy.deepcopy(item)]
        with self.assertRaisesRegex(ValueError, 'NATIVE_ASSET_SEMANTICS_DUPLICATE'):
            internal_proposal(proposal)

    def test_final_schema_separates_proven_text_metadata_system_images_and_public_semantics(self):
        native = self.schema['properties']['native_binding_proposal']['anyOf'][0]['properties']
        binding = native['bindings']['items']['properties']
        fields = [binding['selectors']['items'],
            binding['images']['items']['properties']['selector'],
            {'anyOf': [branch['properties']['selector'] for branch in native['asset_semantics']['items']['anyOf']]}]
        valid = ['q19/prompt/0/header/0', 'q19/prompt/0/cell/1/0',
            'q19/option/A/0/cell/1/0', 'q19/prompt/2']
        invalid = ['q19/table/header/0', 'q19/table/cell/1/0',
            'q19/prompt/header/0', 'q19/prompt/-1', 'context/unknown']
        for field in fields:
            validator = jsonschema.Draft202012Validator(field)
            for selector in valid:
                self.assertTrue(validator.is_valid(selector), selector)
            for selector in invalid:
                self.assertFalse(validator.is_valid(selector), selector)
        text, image, semantics = [jsonschema.Draft202012Validator(field) for field in fields]
        for selector in ['context/title', 'context/section/sec1/title', 'context/seat_label',
                         'context/academic_term', 'context/exam_metrics', 'context/atomic_masses/part/2']:
            self.assertTrue(text.is_valid(selector), selector)
            self.assertFalse(image.is_valid(selector), selector)
            self.assertFalse(semantics.is_valid(selector), selector)
        self.assertFalse(text.is_valid('context/student_fields'))
        self.assertTrue(image.is_valid('context/student_fields'))
        self.assertFalse(semantics.is_valid('context/student_fields'))
        payload = structure_payload(provider_proposal())
        payload['native_binding_proposal']['bindings'][0]['selectors'] = ['q1/prompt/0/header/0']
        self.validator.validate(payload)
        payload['native_binding_proposal']['bindings'][0]['selectors'] = ['q1/table/header/0']
        self.assertFalse(self.validator.is_valid(payload))
