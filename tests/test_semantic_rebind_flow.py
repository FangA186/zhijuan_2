"""Offline admission and serialization checks; never invoke an external model."""
import unittest
from unittest.mock import MagicMock, patch
from reference_code.adapter_contract import RunRequest
from services.hermes_adapter.final_payload import decode_final_payload
from services.hermes_adapter.vision_input import build_user_input
from tools.deepseek_json_contract import output_schema, declared_role, _function_name
from services.workbench.semantic_rebind import request_semantic_rebind, validate_semantic_job


class SemanticRebindFlowTests(unittest.TestCase):
    def test_new_semantic_deadline_does_not_mutate_existing_job(self):
        import copy
        from datetime import datetime
        from services.workbench.semantic_rebind import semantic_deadline
        old = {'created_at': '2026-10-20T00:00:00+00:00', 'deadline_utc': 'unchanged', 'max_calls': 1}
        original = copy.deepcopy(old)
        deadline = semantic_deadline(old['created_at'])
        self.assertGreaterEqual((datetime.fromisoformat(deadline) - datetime.fromisoformat(old['created_at'])).total_seconds(), 1800)
        self.assertEqual(old, original)
        from services.workbench.semantic_rebind_runtime import TemplateSemanticRebindRuntime
        runtime = TemplateSemanticRebindRuntime(adapter=MagicMock())
        job = {**old, 'deadline_utc': deadline, 'job_id': 'j', 'semantic_original_structure': {}, 'semantic_original_native': {}}
        with patch('services.workbench.semantic_rebind_runtime.semantic_rebind_input', return_value={}), \
                patch('services.workbench.semantic_rebind_runtime.parser_vision_inputs', return_value=()):
            request = runtime._request(job, {})
        self.assertEqual(request.deadline_utc, deadline)
        self.assertEqual(request.max_iterations, 1)
        self.assertEqual(old, original)

    def test_role_has_dedicated_strict_contract(self):
        schema = output_schema('template_semantic_rebind')
        self.assertIn('component_roles', schema['properties'])
        import re
        patterns = []
        def collect(node):
            if isinstance(node, dict):
                if 'pattern' in node: patterns.append(node['pattern'])
                for value in node.values(): collect(value)
            elif isinstance(node, list):
                for value in node: collect(value)
        collect(schema)
        self.assertGreaterEqual(len(patterns), 8)
        pattern = schema['properties']['component_roles']['items']['properties']['selector']['pattern']
        self.assertTrue(re.fullmatch(pattern, 'mg1/prompt/0'))
        self.assertFalse(re.fullmatch(pattern, 'mg1/passage/0'))
        self.assertFalse(re.fullmatch(pattern, 'mg1/reading_instruction/0'))
        self.assertNotIn('sections', schema['properties'])
        self.assertEqual(_function_name('template_semantic_rebind'), 'return_native_semantic_rebind_v1')
        self.assertEqual(declared_role({'messages': [{'role': 'system', 'content':
            'Role: template_semantic_rebind.'}]}), 'template_semantic_rebind')

    def test_source_owner_grammar_and_label_hints(self):
        from services.workbench.semantic_selector_contract import selector_contract
        contract = selector_contract({'owner_targets': {'mg1': 'mg_s4_1', 'q1': 'slot1'},
            'native_source': {'paragraphs': [{'paragraph_id': 'xml-p9', 'private_inline_text': ['1.题目', '普通正文']}]}})
        self.assertEqual(contract['source_owner_ids'], ['mg1', 'q1'])
        self.assertNotIn('generated_target_ids_are_not_source_owners', contract)
        self.assertEqual(contract['source_numbered_parts'][0]['paragraph_id'], 'xml-p9')
        self.assertTrue(contract['source_numbered_parts'][0]['require_explicit_label_owner'])

    def test_owner_targets_removed_and_forced_source_roles(self):
        import json
        from services.workbench.semantic_selector_contract import sanitize_owner_input, selector_contract
        payload = {'owner_targets': {'mg1': 'mg_s4_1', 'q1': 's2:slot:1'},
            'native_source': {'paragraphs': [{'paragraph_id': 'xml-p9', 'table_coordinates': {'row': 0},
                'private_inline_text': ['①', '★★☆', '普通正文'], 'image_relationship_ids': ['rId4']}]}}
        sanitize_owner_input(payload)
        payload['selector_contract'] = selector_contract(payload)
        serialized = json.dumps(payload)
        self.assertNotIn('mg_s4_1', serialized)
        self.assertNotIn('s2:slot:1', serialized)
        forced = payload['selector_contract']['source_forced_roles']
        self.assertEqual([entry.get('role') for entry in forced], ['response_blank', 'rating', None, 'diagram'])
        self.assertTrue(all(entry['label_owner_id'] is None for entry in forced))

    def test_excluded_private_input_is_omitted_without_losing_control_anchors(self):
        import copy
        from services.workbench.semantic_private_input import minimize_semantic_input, retained_images
        from services.workbench.semantic_selector_contract import selector_contract
        record = {'manifest': {'entries': [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'images': {'r1': 'q1/prompt/0'}},
            {'paragraph_id': 'xml-p2', 'action': 'exclude', 'images': {}},
            {'paragraph_id': 'xml-p3', 'action': 'blank', 'images': {}}]}}
        frozen = copy.deepcopy(record)
        payload = {'source_segments': [{'text': 'excluded'}], 'native_source': {'paragraphs': [
            {'paragraph_id': 'xml-p1', 'inline_text_parts': 1, 'private_inline_text': ['学生材料'],
             'private_images': [{'relationship_id': 'r1'}, {'relationship_id': 'r2'}]},
            {'paragraph_id': 'xml-p2', 'inline_text_parts': 2, 'private_inline_text': ['private'],
             'private_images': [{'relationship_id': 'r3'}], 'image_relationship_ids': ['r3']},
            {'paragraph_id': 'xml-p3', 'inline_text_parts': 1, 'private_inline_text': ['①']}]}}
        minimize_semantic_input(payload, record)
        self.assertNotIn('source_segments', payload)
        self.assertEqual(len(payload['native_source']['paragraphs']), 3)
        self.assertEqual(payload['native_source']['paragraphs'][1]['inline_text_parts'], 2)
        self.assertNotIn('private_inline_text', payload['native_source']['paragraphs'][1])
        self.assertNotIn('private_images', payload['native_source']['paragraphs'][1])
        self.assertEqual(retained_images(record), {('xml-p1', 'r1')})
        self.assertEqual(record, frozen)
        hints = selector_contract(payload)
        self.assertFalse(any(h['paragraph_id'] in {'xml-p2', 'xml-p3'} for h in hints['source_forced_roles']))

    def test_semantic_vision_reads_only_retained_manifest_images(self):
        from tests.test_parser_vision_inputs import fixture
        from services.workbench.native_vision_inputs import parser_vision_inputs
        with patch('services.workbench.native_vision_inputs.native_source', return_value=fixture()):
            original = parser_vision_inputs({}, {})
            allowed = {(original[0]['paragraph_id'], original[0]['relationship_id'])}
            selected = parser_vision_inputs({}, {}, allowed_images=allowed)
        self.assertEqual(len(original), 2)
        self.assertEqual(len(selected), 1)
        self.assertEqual((selected[0]['paragraph_id'], selected[0]['relationship_id']), next(iter(allowed)))

    def test_rejects_full_structure_instead_of_proposal(self):
        request = MagicMock(role='template_semantic_rebind')
        payload, error = decode_final_payload(request, {'output': '{"sections": []}'})
        self.assertTrue(error.startswith('HERMES_OUTPUT_INVALID'))

    def test_idempotency_replays_without_runtime(self):
        import hashlib, json
        digest = hashlib.sha256(json.dumps(['s', 3, 'semantic-rebind']).encode()).hexdigest()
        jobs = MagicMock(); jobs.find_request_key.return_value = {'request_hash': digest, 'job_id': 'old'}
        with patch('services.workbench.semantic_rebind.ParseJobRepository', return_value=jobs):
            runtime = MagicMock()
            self.assertEqual(request_semantic_rebind('s', 3, 'k', runtime=runtime)['job_id'], 'old')
            runtime.require_isolated_profile.assert_not_called()

    def test_idempotency_key_cannot_change_request(self):
        jobs = MagicMock(); jobs.find_request_key.return_value = {'request_hash': 'other'}
        with patch('services.workbench.semantic_rebind.ParseJobRepository', return_value=jobs):
            with self.assertRaisesRegex(ValueError, '冲突'):
                request_semantic_rebind('s', 3, 'k')

    def test_stale_source_prevents_model_and_adoption(self):
        templates = MagicMock(); templates.get_source_revision.return_value = 2
        workbench = MagicMock(); workbench.get.return_value = None
        job = {'job_id': 'old', 'template_id': 't', 'workbench_session_id': 's', 'max_calls': 1, 'source_revision': 1}
        jobs = MagicMock(); jobs.get.return_value = job
        with patch('services.workbench.semantic_rebind.TemplateDocumentRepository', return_value=templates), \
                patch('services.workbench.semantic_rebind.WorkbenchRepository', return_value=workbench):
            with self.assertRaisesRegex(ValueError, '冻结上下文'):
                validate_semantic_job(job, jobs, {})


if __name__ == '__main__': unittest.main()
