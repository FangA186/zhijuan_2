from copy import deepcopy
import json
from types import SimpleNamespace
import unittest

from services.workbench.structure_group_normalization import normalize_declared_groups
from services.workbench.structures import validate_structure
from tests import test_structure_material_group_overlap as fixtures


class DeclaredGroupTests(unittest.TestCase):
    def test_completed_hermes_payload_is_normalized_before_strict_validation(self):
        from services.hermes_adapter.final_payload import decode_final_payload
        value = fixtures.StructureMaterialGroupOverlapTests().fixture()
        parent = value['sections'][0]['questions'][0]
        parent.pop('material_group_id')
        parent['children'][0].pop('material_group_id')
        decoded, error = decode_final_payload(SimpleNamespace(role='template_structure_parser'),
            {'output': json.dumps(value)})
        self.assertIsNone(error)
        validate_structure(decoded)
        self.assertNotIn('material_group_id', parent)

    def test_complete_inverse_link_without_mutating_original_or_changing_membership(self):
        value = fixtures.StructureMaterialGroupOverlapTests().fixture()
        parent = value['sections'][0]['questions'][0]
        parent.pop('material_group_id')
        parent['children'][0].pop('material_group_id')
        before = deepcopy(value)
        result = normalize_declared_groups(value)
        validate_structure(result)
        self.assertEqual(value, before)
        self.assertEqual(result['material_groups'], value['material_groups'])
        self.assertEqual(result['sections'][0]['questions'][0]['material_group_id'], 'g1')
        self.assertEqual(normalize_declared_groups(result), result)

    def test_conflicting_explicit_link_is_not_rewritten(self):
        value = fixtures.StructureMaterialGroupOverlapTests().fixture()
        value['sections'][0]['questions'][0]['material_group_id'] = 'other'
        with self.assertRaisesRegex(ValueError, '绑定冲突'):
            validate_structure(normalize_declared_groups(value))

    def test_duplicate_or_conflicting_group_membership_still_fails(self):
        value = fixtures.StructureMaterialGroupOverlapTests().fixture()
        value['material_groups'].append({**value['material_groups'][0], 'id': 'other'})
        with self.assertRaises(ValueError):
            validate_structure(normalize_declared_groups(value))

    def test_child_membership_does_not_invent_parent_membership(self):
        value = fixtures.StructureMaterialGroupOverlapTests().fixture()
        value['material_groups'][0]['question_ids'] = ['q1-1']
        value['sections'][0]['questions'][0].pop('material_group_id')
        result = normalize_declared_groups(value)
        self.assertNotIn('material_group_id', result['sections'][0]['questions'][0])


    def test_parent_declared_group_but_missing_from_member_list_is_completed(self):
        from services.workbench.structure_group_normalization import complete_declared_membership
        value = fixtures.StructureMaterialGroupOverlapTests().fixture()
        value['material_groups'][0]['question_ids'] = ['q1-1']
        with self.assertRaisesRegex(ValueError, '绑定冲突'):
            validate_structure(value)
        completed = complete_declared_membership(deepcopy(value))
        self.assertEqual(completed['material_groups'][0]['question_ids'], ['q1', 'q1-1'])
        validate_structure(completed)


if __name__ == '__main__': unittest.main()
