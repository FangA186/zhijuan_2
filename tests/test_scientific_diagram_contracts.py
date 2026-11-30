"""Public/native schema integration and trusted asset shape integrity."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import jsonschema
from services import diagram_assets
from services.exam.student_native_diagrams import asset_shape_matches, safe_semantics, skeleton
from services.scientific_diagrams import validate_spec
from tests.test_scientific_diagrams import scientific

ROOT = Path(__file__).resolve().parents[1]


def nodes(value):
    if isinstance(value, dict):
        yield value
        for item in value.values(): yield from nodes(item)
    elif isinstance(value, list):
        for item in value: yield from nodes(item)


class ScientificDiagramContractTests(unittest.TestCase):
    def test_all_three_public_contracts_accept_scientific_and_reject_unknown_private_fields(self):
        for name in ('public-question', 'student-candidate', 'candidate'):
            schema = json.loads((ROOT/'contracts'/f'{name}.schema.json').read_text())
            branches = [n for n in nodes(schema) if n.get('properties', {}).get('kind', {}).get('const') == 'scientific']
            self.assertTrue(branches, name)
            for branch in branches:
                jsonschema.validate(scientific(), branch)
                for extra in ({'svg': '<svg/>'}, {'private': {'answer': 'x'}}):
                    with self.assertRaises(jsonschema.ValidationError): jsonschema.validate({**scientific(), **extra}, branch)

    def test_all_native_contracts_discriminate_scientific_shapes(self):
        for name in ('template-structure-v1', 'native-template-bindings-v1', 'native-semantic-rebind-v1'):
            schema = json.loads((ROOT/'contracts'/f'{name}.schema.json').read_text())
            branches = [n for n in nodes(schema) if {'diagram_kind', 'diagram_shape'} <= set(n.get('properties', {}))]
            self.assertTrue(branches, name)
            for branch in branches:
                # Full asset semantics objects may require an additional selector field.
                value = {key: 'q/prompt/0' for key in branch.get('required', [])}
                value.update(diagram_kind='scientific', diagram_shape=self.requirement()['diagram_shape'])
                jsonschema.validate(value, branch)
                value['diagram_shape']['answer'] = 'secret'
                with self.assertRaises(jsonschema.ValidationError): jsonschema.validate(value, branch)

    def requirement(self):
        return {'type': 'asset', 'diagram_kind': 'scientific',
                'diagram_shape': {'family': 'apparatus', 'panel_count': 1, 'aspect_ratio': 1.333}}

    def test_materialization_native_resolver_and_family_ratio_panel_shape_are_bound(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(diagram_assets, 'ASSET_DIR', Path(directory)):
            block = diagram_assets.save_diagram(scientific())
            self.assertTrue(diagram_assets.diagram_asset_matches(block['asset_id'], block['alt']))
            self.assertTrue(diagram_assets.load_native_diagram_png(block['asset_id'], block['alt']).startswith(b'\x89PNG'))
            self.assertTrue(asset_shape_matches(block, self.requirement()))
            for changes in ({'family': 'graph'}, {'panel_count': 2}, {'aspect_ratio': 1}):
                wrong = self.requirement(); wrong['diagram_shape'].update(changes)
                self.assertFalse(asset_shape_matches(block, wrong))
            path = Path(directory)/f"{block['asset_id']}.json"
            metadata = json.loads(path.read_text()); metadata['spec']['elements'][0]['box'][0] += 4
            path.write_text(json.dumps(metadata))
            self.assertFalse(asset_shape_matches(block, self.requirement()))

    def test_safe_semantics_skeleton_and_unresolved_asset_fail_closed(self):
        self.assertEqual(safe_semantics(self.requirement())['diagram_kind'], 'scientific')
        spec = skeleton(self.requirement())['spec']; validate_spec(spec)
        self.assertEqual(round(spec['width']/spec['height'], 3), 1.333)
        with self.assertRaises(ValueError): safe_semantics({'type': 'asset'})
        candidate = {'public': {'prompt': [{'type': 'asset', 'asset_id': 'untrusted'}], 'options': [], 'children': []}}
        with self.assertRaises(ValueError): diagram_assets.materialize_public_candidate(candidate)

    def test_author_public_schema_materialize_and_frozen_component_checks_end_to_end(self):
        from tests.test_student_generation import PUBLIC
        from services.hermes_adapter.schema_validator import validate_student_candidate, validate_public_question
        from services.exam.student_generation_input import component_shape_matches, author_slot
        requirement = {**self.requirement(), 'component_path': 'prompt/0', 'source_container': 'inline',
                       'capacity_policy': 'preserve_container_no_truncation'}
        slot = {'native_content_requirements': [requirement], 'source_text': 'PRIVATE_SOURCE_SENTINEL'}
        self.assertNotIn('PRIVATE_SOURCE_SENTINEL', json.dumps(author_slot(slot)))
        public = copy.deepcopy(PUBLIC)
        public['prompt'] = [{'type': 'diagram', 'spec': scientific()}]
        public['options'] = []
        candidate = {'public': public}
        validate_student_candidate(candidate)
        with tempfile.TemporaryDirectory() as directory, patch.object(diagram_assets, 'ASSET_DIR', Path(directory)):
            rendered = diagram_assets.materialize_public_candidate(candidate)
            validate_public_question(rendered['public'])
            self.assertTrue(component_shape_matches(rendered['public'], slot))
            self.assertEqual(set(rendered), {'public'})
            self.assertEqual(candidate['public']['prompt'][0]['type'], 'diagram')
