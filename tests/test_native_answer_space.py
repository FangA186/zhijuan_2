"""Offline trusted native-space freeze and author/render boundary regression."""
from copy import deepcopy
import hashlib
import json
import unittest
from unittest.mock import patch

from services.blueprint.template_slots import build_template_slots
from services.exam.generation_context import public_leaf_skeleton
from services.exam.student_generation_input import author_slot, component_shape_matches
from services.exam.template_structure import safe_template_structure
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_render import render_native_public
from services.workbench.native_requirements import attach_native_requirements, answer_space_requirements
from services.workbench.native_template_workflow import question_slots
from services.workbench.template_binding import project_structure
from tests.test_student_native_flow_fixture import fixture


class NativeAnswerSpaceTests(unittest.TestCase):
    def chain(self):
        raw, structure, proposal, _ = fixture()
        structure['sections'][0]['questions'][0]['children'][0]['kind'] = 'short_answer'
        # Parent and asset-only answer owner have no ordinary lines. Child2 has two.
        for binding in proposal['bindings']:
            if binding.get('answer_space_for') in {'parent', 'child1'}:
                binding['action'] = 'exclude'
                binding.pop('answer_space_for')
        manifest = compile_native_manifest(raw, structure, proposal['bindings'],
            student_section_id=proposal['student_section_id'])
        record = {'manifest': manifest, 'question_slots': question_slots(structure),
                  'asset_semantics': proposal['asset_semantics']}
        projected, _ = project_structure(structure)
        context = {'structure': safe_template_structure(projected)}
        spec = {'generation_mode': 'student_only', 'subject_code': 'chinese',
            'subject_label': '语文', 'taught_scope': {'topics': [], 'excluded_topics': []},
            'sections': [{'id': 's1', 'title': '阅读与拼音', 'question_type': 'material_group',
                          'count': 2, 'total_score_x100': 200}]}
        with patch('services.workbench.repository.WorkbenchRepository') as repository, patch(
                'services.workbench.native_template_workflow.native_admission') as admission:
            repository.return_value.get.return_value = {'state': {'native_template': record}}
            frozen = attach_native_requirements(spec, context, 'offline-native')
            admission.assert_called_once()
        return raw, structure, record, context, frozen, spec

    def test_defaults_fail_renderer_before_fix_and_frozen_counts_survive_author(self):
        raw, structure, record, old, frozen, spec = self.chain()
        default = build_template_slots(spec, old['structure'])[0]
        self.assertEqual(default['child_slots'][0]['answer_space_lines'], 6)
        self.assertEqual(default['answer_space_lines'], 6)
        slot = build_template_slots(spec, frozen['structure'])[0]
        self.assertEqual([slot['answer_space_lines'], *[
            child['answer_space_lines'] for child in slot['child_slots']]], [0, 0, 2])
        for source in [slot, *slot['child_slots']]:
            public = public_leaf_skeleton(source, 'test')
            self.assertEqual(author_slot(source)['answer_space_lines'], public['answer_space_lines'])
        bad = public_leaf_skeleton(default['child_slots'][0], 'child1')
        # Real renderer guard runs before atom consumption; unchanged source geometry.
        with self.assertRaisesRegex(ValueError, 'NATIVE_ANSWER_SPACE_UNMAPPED'):
            render_native_public(raw, structure, record['manifest'], [bad])
        self.assertNotIn('answer_space_lines', old['structure']['sections'][0]['slots'][0])
        self.assertEqual(record['asset_semantics']['child1/prompt/1']['diagram_shape']['blank_count'], 2)

    def test_native_generated_mismatch_fails_before_render_but_legacy_unchanged(self):
        slot = {'native_content_requirements': [], 'answer_space_lines': 0}
        for value in (1, -1, True, None):
            self.assertFalse(component_shape_matches({'answer_space_lines': value}, slot))
        self.assertTrue(component_shape_matches({'answer_space_lines': 0}, slot))
        self.assertFalse(component_shape_matches({'answer_space_lines': 1}, {**slot, 'answer_space_lines': 2}))
        self.assertTrue(component_shape_matches({'answer_space_lines': 99}, {'answer_space_lines': 0}))
        parent = {**slot, 'child_slots': [{**slot, 'answer_space_lines': 2}]}
        self.assertTrue(component_shape_matches({'answer_space_lines': 0,
            'children': [{'answer_space_lines': 2}]}, parent))
        self.assertFalse(component_shape_matches({'answer_space_lines': 0,
            'children': [{'answer_space_lines': 3}]}, parent))

    def test_no_owner_or_asset_blanks_counted_as_lines_and_invalid_mapping_rejected(self):
        self.assertEqual(answer_space_requirements({'entries': [
            {'action': 'blank'}, {'action': 'replace', 'images': {'rid': 'q/prompt/0'}}]}, {'q': 'slot'}),
            {'slot': 0})
        for entry in ({'action': 'replace', 'answer_space_for': 'q'},
                      {'action': 'blank', 'answer_space_for': 'unknown'}):
            with self.assertRaises(ValueError):
                answer_space_requirements({'entries': [entry]}, {'q': 'slot'})

    def test_snapshot_and_slots_fingerprint_include_frozen_spaces(self):
        _, _, _, _, frozen, spec = self.chain()
        slots = build_template_slots(spec, frozen['structure'])
        fingerprint = lambda value: hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
        before = fingerprint({'template_snapshot': frozen, 'slots': slots})
        changed = deepcopy(frozen)
        changed['structure']['sections'][0]['slots'][0]['answer_space_lines'] = 1
        changed_slots = build_template_slots(spec, changed['structure'])
        self.assertNotEqual(before, fingerprint({'template_snapshot': changed, 'slots': changed_slots}))


if __name__ == '__main__':
    unittest.main()
