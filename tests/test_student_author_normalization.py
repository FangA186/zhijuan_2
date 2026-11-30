"""Student decoder shares narrow frozen-skeleton optional group normalization."""
import copy
import json
from types import SimpleNamespace
import unittest

from services.hermes_adapter.final_payload import decode_final_payload
from services.hermes_adapter.schema_validator import validate_student_candidate
from tests.test_student_generation import PUBLIC


class StudentAuthorNormalizationTests(unittest.TestCase):
    def decode(self, public, skeleton=None, **extras):
        request = SimpleNamespace(role='student_author', input_payload={
            'output_skeleton': {'public': skeleton or copy.deepcopy(PUBLIC)}})
        value = {'public': public, **extras}
        state = {'status': 'completed', 'completed': True, 'partial': False, 'output': json.dumps(value)}
        result = decode_final_payload(request, state)
        self.assertEqual(json.loads(state['output']), value)
        return result

    def test_only_matching_frozen_absent_blank_group_is_removed(self):
        public = {**copy.deepcopy(PUBLIC), 'material_group_id': ''}
        payload, error = self.decode(public)
        self.assertIsNone(error)
        self.assertNotIn('material_group_id', payload['public'])
        self.assertEqual(public['material_group_id'], '')
        validate_student_candidate(payload)

    def test_expected_binding_and_unknown_identity_not_silently_removed(self):
        public = {**copy.deepcopy(PUBLIC), 'material_group_id': ''}
        for skeleton in ({**PUBLIC, 'material_group_id': 'group1'}, {**PUBLIC, 'local_id': 'other'}):
            payload, error = self.decode(public, skeleton=skeleton)
            self.assertIsNotNone(error)
            self.assertEqual(payload['public']['material_group_id'], '')

    def test_nonblank_and_wrongtyped_ids_are_unchanged(self):
        for group in ('group1', ' ', None, 1):
            payload, _ = self.decode({**PUBLIC, 'material_group_id': group})
            self.assertEqual(payload['public']['material_group_id'], group)

    def test_private_root_and_nested_answer_fields_still_rejected(self):
        public = {**copy.deepcopy(PUBLIC), 'material_group_id': ''}
        for extra in ({'private': {}}, {'answers': []}):
            _, error = self.decode(public, **extra)
            self.assertIsNotNone(error)
        _, error = self.decode({**public, 'correct_option_ids': []})
        self.assertIsNotNone(error)

    def test_missing_frozen_skeleton_preserves_invalid_empty_group(self):
        request = SimpleNamespace(role='student_author', input_payload={})
        payload, error = decode_final_payload(request, {'output': json.dumps({
            'public': {**PUBLIC, 'material_group_id': ''}})})
        self.assertIsNotNone(error)
        self.assertEqual(payload['public']['material_group_id'], '')
