"""Restricted repair proof using real OOXML and trusted compiler, without a model."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import unittest
from unittest.mock import Mock, patch
from docx import Document
from services.workbench.structure_repair import repair_eligibility, repair_plan, validate_repair
from services.workbench.structure_repair_runtime import attach_repair_input
from tests.test_native_proposal_strict_schema import structure_payload


class StructureRepairTests(unittest.TestCase):
    def setUp(self):
        doc = Document()
        for text in ['shared', 'part one', 'part two', 'blank']: doc.add_paragraph(text)
        output = BytesIO(); doc.save(output); self.source = output.getvalue()
        self.bundle = {'assets': [{'role': 'original', 'filename': 'synthetic.docx',
            'storage_key': 'private', 'sha256': sha256(self.source).hexdigest()}]}
        self.original = structure_payload(None)
        parent = self.original['sections'][0]['questions'][0]
        child = deepcopy(parent)
        parent['children'] = [{**child, 'id': 'child1', 'score_x100': 50},
            {**child, 'id': 'child2', 'score_x100': 50}]
        parent['material_group_id'] = 'g1'
        for item in parent['children']: item['material_group_id'] = 'g1'
        self.original['material_groups'] = [{'id': 'g1', 'question_ids': ['q1'], 'source_pages': [1]}]
        self.original['native_binding_proposal'] = {'schema_version': 1,
            'source_sha256': sha256(self.source).hexdigest(), 'bindings': [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0'], 'images': []},
            {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': ['q1/prompt/1'], 'images': []},
            {'paragraph_id': 'xml-p3', 'action': 'replace', 'selectors': ['child2/prompt/0'], 'images': []},
            {'paragraph_id': 'xml-p4', 'action': 'blank', 'answer_space_for': 'child1',
                'selectors': [None], 'images': []}], 'asset_semantics': []}
        patcher = patch('services.workbench.native_template_workflow.TemplateFileStore',
            return_value=Mock(read=Mock(return_value=self.source)))
        patcher.start(); self.addCleanup(patcher.stop)
        self.plan = repair_plan(self.original, self.bundle)
        self.fixed = deepcopy(self.original)
        self.fixed['native_binding_proposal']['bindings'][1]['selectors'] = ['child1/prompt/0']

    def test_single_missing_owner_can_be_repaired_without_structure_change(self):
        self.assertEqual(self.plan['missing_owners'], ['child1'])
        self.assertEqual(self.plan['allowed_owners'], ['child1', 'q1'])
        result = validate_repair(self.original, self.fixed, self.plan, self.bundle)
        self.assertEqual(result['system_validation']['status'], 'DRAFT_ONLY_READY')

    def test_no_question_score_or_blank_changes_are_permitted(self):
        cases = []
        changed = deepcopy(self.fixed); changed['header']['title'] = 'changed'; cases.append(changed)
        changed = deepcopy(self.fixed); changed['sections'][0]['questions'][0]['children'][0]['score_x100'] = 49
        cases.append(changed)
        changed = deepcopy(self.fixed); changed['native_binding_proposal']['bindings'][3]['action'] = 'exclude'
        cases.append(changed)
        changed = deepcopy(self.fixed); changed['native_binding_proposal']['bindings'][2]['selectors'] = ['child1/prompt/1']
        cases.append(changed)
        for changed in cases:
            with self.subTest(changed=cases.index(changed)), self.assertRaises(ValueError):
                validate_repair(self.original, changed, self.plan, self.bundle)

    def test_request_rechecks_bounds_and_freezes_original_input(self):
        job = {'repair_attempt': 1, 'max_calls': 1, 'repair_original_structure': self.original,
            'repair_plan': self.plan}
        data = {}; attach_repair_input(job, self.bundle, data)
        self.assertEqual(data['binding_repair']['missing_owners'], ['child1'])
        job['max_calls'] = 2
        with self.assertRaises(ValueError): attach_repair_input(job, self.bundle, {})

    def test_unknown_active_or_second_attempt_never_eligible(self):
        base = {'status': 'FAILED', 'output_mode': 'structure_only',
            'hermes_native_status': 'completed', 'hermes_run_id': 'run_parent'}
        self.assertTrue(repair_eligibility(base)['eligible'])
        for field, value in [('status', 'RECONCILING'), ('status', 'RUNNING'),
                ('hermes_native_status', 'running'), ('repair_attempt', 1), ('stop_requested', True)]:
            self.assertFalse(repair_eligibility({**base, field: value})['eligible'])

    def test_sparse_table_or_gapped_prompt_shape_cannot_be_saved(self):
        from services.workbench.structure_repair_shape import validate_shape_closure
        for selectors in [['q1/prompt/1'], ['q1/prompt/0/header/0', 'q1/prompt/0/cell/1/0']]:
            record = {'question_slots': {'q1': 'slot1'}, 'asset_semantics': {},
                'manifest': {'entries': [{'selectors': selectors, 'images': {}}]}}
            with self.assertRaises(ValueError): validate_shape_closure(record)
