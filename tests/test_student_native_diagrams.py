"""Native shape constraints survive allowlisting and trusted image conversion."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from services.exam.student_generation_input import author_slot, component_shape_matches
from services.exam.student_generation_skeleton import apply_shape
from services.diagram_assets import materialize_public_candidate
from tests.test_student_generation import PUBLIC


def requirement(kind='pinyin', shape=None):
    return {'component_path': 'prompt/0', 'type': 'asset', 'source_container': 'inline',
            'capacity_policy': 'preserve_container_no_truncation', 'diagram_kind': kind,
            'diagram_shape': shape or {'syllable_count': 2, 'blank_count': 2}}


class StudentNativeDiagramTests(unittest.TestCase):
    def test_semantics_allowlist_rejects_missing_unknown_and_answer_fields(self):
        item = requirement()
        item['source_text'] = 'SECRET'
        slot = author_slot({'native_content_requirements': [item]})
        self.assertNotIn('source_text', slot['native_content_requirements'][0])
        self.assertEqual(slot['native_content_requirements'][0]['diagram_shape'], item['diagram_shape'])
        for changed in ({'diagram_shape': {'answers': ['SECRET']}}, {'diagram_kind': 'unknown'},
                        {'diagram_shape': {'syllable_count': True, 'blank_count': 1}}):
            with self.assertRaises(ValueError):
                author_slot({'native_content_requirements': [{**item, **changed}]})
        del item['diagram_kind']
        del item['diagram_shape']
        with self.assertRaisesRegex(ValueError, 'SEMANTICS_REQUIRED'):
            author_slot({'native_content_requirements': [item]})

    def test_each_kind_skeleton_and_materialized_shape_match(self):
        cases = [requirement(), requirement('dialogue', {'speaker_count': 2}),
            requirement('mind_map', {'node_count': 3, 'blank_node_count': 1, 'edges': [[0, 1], [1, 2]]})]
        with tempfile.TemporaryDirectory() as directory, patch('services.diagram_assets.ASSET_DIR', Path(directory)):
            for item in cases:
                slot = {'native_content_requirements': [item]}
                public = apply_shape(deepcopy(PUBLIC), slot)
                self.assertEqual(public['prompt'][0]['spec']['kind'], item['diagram_kind'])
                rendered = materialize_public_candidate({'public': public})['public']
                self.assertTrue(component_shape_matches(rendered, slot))
                other = requirement('dialogue', {'speaker_count': 2}) if item['diagram_kind'] != 'dialogue' else requirement()
                self.assertFalse(component_shape_matches(rendered, {'native_content_requirements': [other]}))
                if item['diagram_kind'] == 'pinyin':
                    wrong = requirement(shape={'syllable_count': 3, 'blank_count': 3})
                    self.assertFalse(component_shape_matches(rendered, {'native_content_requirements': [wrong]}))
                if item['diagram_kind'] == 'mind_map':
                    wrong = requirement('mind_map', {'node_count': 3, 'blank_node_count': 1, 'edges': [[0, 2]]})
                    self.assertFalse(component_shape_matches(rendered, {'native_content_requirements': [wrong]}))
                    metadata = Path(directory) / f"{rendered['prompt'][0]['asset_id']}.json"
                    metadata.write_text('{}')
                    self.assertFalse(component_shape_matches(rendered, slot))

    def test_student_role_reaches_actual_hermes_adapter_without_network(self):
        from unittest.mock import Mock
        from services.hermes_adapter.adapter import HermesDeepSeekAdapter
        from services.hermes_adapter.runtime_factory import RuntimeFactory
        from services.exam.student_generation import generate_student
        from tests.test_student_generation import StudentGenerationTests
        from tools.deepseek_json_contract import output_schema
        ctx, recording, _ = StudentGenerationTests().context([{'public': PUBLIC}])
        generate_student(ctx, (), (), None)
        request = recording.calls[0]
        transport = Mock(api_key='', base_url='http://offline.invalid')
        adapter = HermesDeepSeekAdapter(transport=transport)
        self.assertIs(RuntimeFactory(adapter).get_runtime_for_role('student_author'), adapter)
        adapter.run_stage(request)
        dispatched = transport.run_stage.call_args.args[0]
        self.assertEqual(dispatched.role, 'student_author')
        self.assertEqual(dispatched.schema_name, 'student_candidate')
        self.assertEqual(dispatched.input_payload['skill_name'], 'student-question-author')
        from services.hermes_adapter.run_request import build_run_body
        body = build_run_body(dispatched)
        self.assertIn('Role: student_author.', body['instructions'])
        self.assertIn('diagram_kind', body['instructions'])
        self.assertIn('根字段只有public', body['instructions'])
        self.assertNotIn('skill_instructions', body['input'])
        schema = output_schema('student_author')
        def verify(node):
            if isinstance(node, dict):
                if node.get('type') == 'object':
                    self.assertFalse(node['additionalProperties'])
                    self.assertEqual(set(node['required']), set(node.get('properties', {})))
                if node.get('type') == 'array':
                    self.assertIn('items', node)
                for child in node.values():
                    verify(child)
            elif isinstance(node, list):
                for child in node:
                    verify(child)
        verify(schema)
