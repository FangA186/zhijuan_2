"""Freeze public/context partitions while allowing bounded material owner rebinds."""
import copy
import hashlib
import unittest
from unittest.mock import Mock, patch
from tests.test_native_semantics_v2 import fixture
from services.workbench.native_semantic_guard import validate_rebind_scope
from services.workbench.native_semantic_compiler import compile_semantic_rebind
from services.workbench.native_template_workflow import compile_proposal, freeze_native
from services.workbench.native_proposal import strict_proposal


class SemanticContextGuardTests(unittest.TestCase):
    def compiler_fixture(self, store):
        raw, structure, manifest, roles = fixture()
        store.return_value = Mock(read=Mock(return_value=raw))
        structure.update(template_id='template', version=1)
        bundle = {'assets': [{'role': 'original', 'filename': 'source.docx', 'storage_key': 'source',
                             'sha256': hashlib.sha256(raw).hexdigest()}]}
        bindings = [{k: v for k, v in entry.items() if k != 'node_hash'} for entry in manifest['entries']]
        original = copy.deepcopy(bindings)
        for index in range(5): original[index]['selectors'] = [f'q11/prompt/{index}']
        proposal = {'schema_version': 1, 'source_sha256': bundle['assets'][0]['sha256'],
                    'student_section_id': None, 'bindings': original, 'asset_semantics': {}}
        previous = compile_proposal(bundle, structure, proposal)
        response = strict_proposal({**proposal, 'bindings': bindings, 'component_roles': roles})
        return raw, structure, bundle, previous, response

    def test_full_compiler_rejects_losing_public_rating_to_unused_context_selector(self):
        with patch('services.workbench.native_template_workflow.TemplateFileStore') as store:
            _, structure, bundle, previous, response = self.compiler_fixture(store)
            response['bindings'][3]['selectors'] = ['context/title']
            response['component_roles'] = [r for r in response['component_roles'] if r['selector'] != 'mg1/prompt/3']
            with self.assertRaisesRegex(ValueError, 'NATIVE_SEMANTIC_CONTEXT_PARTITION_CHANGED'):
                compile_semantic_rebind(bundle, structure, response, previous_record=previous)

    def test_full_compiler_accepts_legitimate_v1_to_v2_without_mutating_source(self):
        with patch('services.workbench.native_template_workflow.TemplateFileStore') as store:
            _, structure, bundle, previous, response = self.compiler_fixture(store)
            original, candidate = copy.deepcopy(previous), copy.deepcopy(response)
            snapshot = freeze_native(previous, structure, bundle)
            result = compile_semantic_rebind(bundle, structure, response, previous_record=previous)
            self.assertEqual(len(result['semantic_profile']['components']), 6)
            self.assertEqual(previous, original)
            self.assertEqual(response, candidate)
            self.assertEqual(freeze_native(previous, structure, bundle), snapshot)

    def scope(self, old_parts, new_parts):
        structure = {'sections': [{'questions': [{'id': 'q11', 'material_group_id': 'mg1',
                                                   'children': [{'id': 'q11_1'}]}]}]}
        binding = {'paragraph_id': 'xml-p1', 'action': 'replace', 'answer_space_for': None,
                   'selectors': old_parts, 'images': {}}
        previous = {'manifest': {'source_sha256': 'frozen', 'student_section_id': None,
                                 'entries': [binding]}, 'asset_semantics': {}}
        proposal = {'source_sha256': 'frozen', 'student_section_id': None,
                    'bindings': [{**copy.deepcopy(binding), 'selectors': new_parts}], 'asset_semantics': {}}
        before = copy.deepcopy((previous, proposal))
        validate_rebind_scope(structure, previous, proposal)
        self.assertEqual((previous, proposal), before)

    def test_grouped_paragraph_keeps_existing_context_selector_exactly(self):
        for new_parts in (['context/grade_label', 'mg1/prompt/0'],
                          ['mg1/prompt/0', 'context/title']):
            with self.assertRaisesRegex(ValueError, 'CONTEXT_PARTITION_CHANGED'):
                self.scope(['context/title', 'q11/prompt/0'], new_parts)

    def test_context_cannot_be_promoted_to_noncontext_to_hide_another_atom(self):
        with self.assertRaisesRegex(ValueError, 'CONTEXT_PARTITION_CHANGED'):
            self.scope(['context/title', 'q11/prompt/0'], ['mg1/prompt/0', 'context/title'])

    def test_unchanged_context_and_multi_option_parts_allow_owner_rebinding(self):
        self.scope(['context/title', ['q11/option/A/0', 'q11/option/B/0'], 'q11/prompt/0'],
                   ['context/title', ['q11_1/option/A/0', 'q11_1/option/B/0'], 'mg1/prompt/0'])

    def test_original_atom_count_guard_still_rejects_dropping_composite_option(self):
        with self.assertRaisesRegex(ValueError, 'SOURCE_ATOMS_CHANGED'):
            self.scope([['q11/option/A/0', 'q11/option/B/0']], ['q11_1/option/A/0'])
