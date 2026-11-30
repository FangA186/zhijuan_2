"""Provider-visible constraints reject the same mismatched image kinds as the server."""
import json
from pathlib import Path
import unittest
import jsonschema
from tools.deepseek_json_contract import output_schema, strict_schema


class SchemaParityTests(unittest.TestCase):
    def test_every_kind_shape_cross_product_is_consistent(self):
        root = json.loads(Path('contracts/template-structure-v1.schema.json').read_text())
        def asset(schema):
            return schema['properties']['native_binding_proposal']['anyOf'][0]['properties']['asset_semantics']['items']
        local, wire = [jsonschema.Draft202012Validator(asset(s)) for s in
                       (root, output_schema('template_structure_parser'))]
        shapes = {'pinyin': {'syllable_count': 2, 'blank_count': 2},
                  'dialogue': {'speaker_count': 2},
                  'mind_map': {'node_count': 2, 'blank_node_count': 0, 'edges': [[0, 1]]},
                  'scientific': {'family': 'graph', 'panel_count': 1, 'aspect_ratio': 1.5}}
        for kind in shapes:
            for shape_kind, shape in shapes.items():
                value = {'selector': 'q1/prompt/0', 'diagram_kind': kind, 'diagram_shape': shape}
                self.assertEqual(local.is_valid(value), kind == shape_kind)
                self.assertEqual(wire.is_valid(value), local.is_valid(value))

    def test_unknown_constraints_cannot_disappear_silently(self):
        with self.assertRaisesRegex(ValueError, 'SCHEMA_KEYWORD_UNSUPPORTED'):
            strict_schema({'type': 'object', 'not': {'required': ['answer']}})
        with self.assertRaisesRegex(ValueError, 'SCHEMA_ONEOF_OVERLAP'):
            strict_schema({'oneOf': [{'type': 'string'}, {'type': 'string', 'minLength': 1}]})
        with self.assertRaisesRegex(ValueError, 'SCHEMA_ONEOF_OVERLAP'):
            strict_schema({'oneOf': [
                {'properties': {'a': {'type': 'string'}}, 'required': ['a'], 'additionalProperties': False},
                {'properties': {'b': {'type': 'string'}}, 'required': ['b'], 'additionalProperties': False}]})

    def test_array_bounds_and_patterns_survive(self):
        schema = strict_schema({'type': 'array', 'minItems': 2, 'maxItems': 3,
            'uniqueItems': True, 'items': {'type': 'string', 'pattern': '^q[0-9]+$'}})
        validator = jsonschema.Draft202012Validator(schema)
        for value in [[], ['q1'], ['q1', 'q1'], ['q1', 'bad'], ['q1', 'q2', 'q3', 'q4']]:
            self.assertFalse(validator.is_valid(value))
        self.assertTrue(validator.is_valid(['q1', 'q2']))


if __name__ == '__main__': unittest.main()
