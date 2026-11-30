"""Same-group explicit descendants are idempotent; conflicting ownership is rejected."""
from copy import deepcopy
import unittest
from services.workbench.structures import validate_structure
from tests.test_native_proposal_strict_schema import structure_payload


class StructureMaterialGroupOverlapTests(unittest.TestCase):
    def fixture(self):
        value = structure_payload(None)
        parent = value['sections'][0]['questions'][0]
        child = deepcopy(parent)
        child.update(id='q1-1', number_label='(1)', material_group_id='g1')
        parent.update(material_group_id='g1', children=[child])
        value['material_groups'] = [{'id': 'g1', 'question_ids': ['q1', 'q1-1'],
            'source_pages': [1]}]
        return value

    def test_parent_and_explicit_descendant_in_same_group_are_consistent(self):
        value = self.fixture()
        self.assertIs(validate_structure(value), value)

    def test_parent_and_descendant_assigned_to_different_groups_are_rejected(self):
        value = self.fixture()
        value['material_groups'][0]['question_ids'] = ['q1']
        value['material_groups'].append({**value['material_groups'][0],
            'id': 'g2', 'question_ids': ['q1-1']})
        with self.assertRaisesRegex(ValueError, '多个共享材料组'):
            validate_structure(value)

    def test_repeated_explicit_ids_are_still_rejected(self):
        value = self.fixture()
        value['material_groups'][0]['question_ids'].append('q1-1')
        with self.assertRaisesRegex(ValueError, '引用重复'):
            validate_structure(value)
