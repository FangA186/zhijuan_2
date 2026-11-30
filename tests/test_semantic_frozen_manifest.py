"""Immutable source identity reaches private semantic input without source leakage."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from services.workbench.native_semantic_compiler import semantic_rebind_input
from services.workbench.semantic_private_input import minimize_semantic_input
from services.workbench.semantic_selector_contract import sanitize_owner_input


class SemanticFrozenManifestTests(TestCase):
    def test_supplied_student_boundary_and_explicit_null_survive_input_minimization(self):
        for boundary in ('xml-p141', None):
            with self.subTest(boundary=boundary):
                manifest = {'source_sha256': 'd' * 64, 'student_section_id': boundary,
                    'manifest_digest': 'private-digest', 'entries': [
                        {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0'], 'images': {}},
                        {'paragraph_id': 'xml-p2', 'action': 'exclude', 'selectors': [], 'images': {}}]}
                record = {'manifest': manifest, 'asset_semantics': {}}
                original = deepcopy(record)
                inventory = {'paragraphs': [
                    {'paragraph_id': 'xml-p1', 'private_inline_text': ['student']},
                    {'paragraph_id': 'xml-p2', 'private_inline_text': ['ANSWER-SENTINEL'],
                     'private_images': [{'relationship_id': 'teacher'}]},
                    {'paragraph_id': 'xml-p3', 'private_inline_text': ['UNMAPPED-SENTINEL']}]}
                facts = {f'xml-p{i}': {'source_order': i, 'table_coordinates': None} for i in (1, 2, 3)}
                with patch('services.workbench.native_template_workflow.native_source', return_value=b'source'), \
                     patch('services.workbench.native_template_workflow.parser_native_input', return_value=inventory), \
                     patch('services.reference_layout.native_semantics.source_facts', return_value=facts), \
                     patch('services.reference_layout.native_semantics.question_slots_v2', return_value={'q1': 's1:slot:1'}):
                    payload = semantic_rebind_input({}, {'sections': [], 'material_groups': []}, record)
                minimize_semantic_input(payload, record)
                sanitize_owner_input(payload)
                self.assertEqual(payload['frozen_manifest'], {
                    'source_sha256': 'd' * 64, 'student_section_id': boundary})
                self.assertNotIn('ANSWER-SENTINEL', str(payload))
                self.assertNotIn('UNMAPPED-SENTINEL', str(payload))
                self.assertEqual(payload['native_source']['paragraphs'][2]['frozen_action'], 'unmapped')
                self.assertNotIn('private_images', payload['native_source']['paragraphs'][1])
                self.assertNotIn('manifest_digest', payload['frozen_manifest'])
                self.assertEqual(payload['required_component_role_count'], 1)
                self.assertEqual(payload['required_component_role_parts'], [{'paragraph_id': 'xml-p1',
                    'part_index': 0, 'kind': 'text', 'required_role_count': 1}])
                self.assertEqual(record, original)
                from services.workbench.semantic_rebind_runtime import TemplateSemanticRebindRuntime
                job = {'job_id': 'job', 'deadline_utc': '2026-10-20T23:00:00+00:00',
                       'semantic_original_structure': {}, 'semantic_original_native': record}
                with patch('services.workbench.semantic_rebind_runtime.semantic_rebind_input', return_value=payload), \
                     patch('services.workbench.semantic_rebind_runtime.parser_vision_inputs', return_value=()):
                    request = TemplateSemanticRebindRuntime(adapter=object())._request(job, {})
                self.assertEqual(request.input_payload['input']['frozen_manifest'], payload['frozen_manifest'])
                self.assertNotIn('ANSWER-SENTINEL', str(request.input_payload))

    def test_missing_authoritative_field_fails_before_reading_source(self):
        for manifest in ({}, {'source_sha256': 'd' * 64}, {'student_section_id': None}):
            with patch('services.workbench.native_template_workflow.native_source') as source:
                with self.assertRaisesRegex(ValueError, 'FROZEN_MANIFEST_REQUIRED'):
                    semantic_rebind_input({}, {}, {'manifest': manifest})
                source.assert_not_called()
