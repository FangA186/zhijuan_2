"""Prior rejected candidates remain advisory, scoped, and revalidated."""
from copy import deepcopy
import unittest
from unittest.mock import patch
from services.workbench.structure_repair_feedback import previous_candidate_feedback
from services.workbench.structure_repair_shape import shape_diagnostics


class RepairFeedbackTests(unittest.TestCase):
    def test_trusted_sparse_table_diagnostics_enumerate_exact_extra_atoms(self):
        record = {'question_slots': {'q19': 'slot'}, 'asset_semantics': {}, 'manifest': {'entries': [
            {'selectors': ['q19/prompt/0/header/0', 'q19/prompt/0/header/1',
                'q19/prompt/0/cell/0/1', 'q19/prompt/0/cell/1/0'], 'images': {}}]}}
        diagnostic = shape_diagnostics(record)
        self.assertEqual(diagnostic['missing_atoms'], [])
        self.assertEqual(diagnostic['extra_atoms'], ['q19/prompt/0/cell/0/0', 'q19/prompt/0/cell/1/1'])

    def test_candidate_identity_guard_precedes_diagnostics(self):
        for candidate in ({'template_id': 'other', 'version': 1}, {'template_id': 't', 'version': 2}):
            with self.assertRaises(ValueError):
                previous_candidate_feedback({'template_id': 't', 'version': 1}, candidate, {}, {})

    def test_only_prevalidated_scope_gets_advisory_candidate_and_original_is_frozen(self):
        original = {'template_id': 't', 'version': 1, 'native_binding_proposal': {'original': True}}
        candidate = {**deepcopy(original), 'native_binding_proposal': {'candidate': True}}
        snapshot = deepcopy(original)
        diagnostics = {'missing_atoms': [], 'extra_atoms': ['q19/prompt/0/cell/1/1']}
        with patch('services.workbench.structure_repair.validate_repair',
                side_effect=ValueError('NATIVE_REPAIR_PUBLIC_SHAPE_NOT_CLOSED')), \
                patch('services.workbench.native_template_workflow.compile_proposal', return_value={}), \
                patch('services.workbench.structure_repair_shape.shape_diagnostics', return_value=diagnostics):
            feedback = previous_candidate_feedback(original, candidate, {'shape_repair_owners': ['q19']}, {})
            self.assertFalse(feedback['accepted'])
            self.assertEqual(feedback['candidate'], candidate)
            self.assertEqual(feedback['owners'], ['q19'])
            self.assertIsNone(previous_candidate_feedback(original, candidate, {'shape_repair_owners': ['q9']}, {}))
        self.assertEqual(original, snapshot)
        with patch('services.workbench.structure_repair.validate_repair', side_effect=ValueError('frozen violation')):
            self.assertIsNone(previous_candidate_feedback(original, candidate, {}, {}))
