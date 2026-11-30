"""Fail-closed validation of reference-layout binding proposals."""
import unittest

from services.draft_first.layout_binding import (answerable_nodes, binding_hash,
                                                sealed_binding, validate_binding_proposal)


def content():
    return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 3, 'title': '卷',
            'status': 'EDITABLE_DRAFT', 'completeness_issues': [],
            'nodes': [
                {'node_id': 's1', 'kind': 'section', 'parent_id': None, 'order': 0,
                 'number_label': None, 'text': '一、积累', 'asset': None, 'source_refs': []},
                {'node_id': 'q1', 'kind': 'question', 'parent_id': 's1', 'order': 0,
                 'number_label': '1', 'text': '选择', 'asset': None, 'source_refs': []},
                {'node_id': 'q1a', 'kind': 'subquestion', 'parent_id': 'q1', 'order': 0,
                 'number_label': '1', 'text': '（1）', 'asset': None, 'source_refs': []},
                {'node_id': 'o1', 'kind': 'option', 'parent_id': 'q1', 'order': 1,
                 'number_label': None, 'text': 'A. 一', 'asset': None, 'source_refs': []},
            ]}


def make_binding():
    return {'schema_version': 1, 'strategy': 'reference_major_layout_v1', 'layout_revision': 1,
            'content_revision': 3, 'structure_version': 1,
            'template_hashes': {'layout_profile_hash': 'a' * 64, 'original_template_sha256': None,
                                'converted_template_sha256': 'b' * 64},
            'mapping': {'regions': [{'region_id': 'r1'}],
                        'question_nodes': [{'node_id': 'q1', 'region_ref': 'r1'},
                                           {'node_id': 'q1a', 'region_ref': 'r1'}],
                        'scoring_fields': []},
            'check_result': 'NEEDS_REVIEW', 'render_assets': []}


class LayoutBindingTests(unittest.TestCase):
    def test_complete_binding_is_accepted_and_sealable(self):
        binding = make_binding()
        self.assertEqual(answerable_nodes(content()), {'q1', 'q1a'})
        validate_binding_proposal(binding, content())
        sealed = sealed_binding(binding)
        self.assertEqual(len(sealed['binding_hash']), 64)
        self.assertEqual(sealed['binding_hash'], binding_hash(sealed))
        validate_binding_proposal(sealed, content())

    def test_hash_mismatch_is_rejected(self):
        binding = make_binding()
        binding['binding_hash'] = 'f' * 64
        with self.assertRaises(ValueError) as ctx:
            validate_binding_proposal(binding, content())
        self.assertIn('binding_hash', str(ctx.exception))

    def test_unmapped_answerable_node_is_rejected(self):
        binding = make_binding()
        binding['mapping']['question_nodes'] = [{'node_id': 'q1', 'region_ref': 'r1'}]
        with self.assertRaises(ValueError) as ctx:
            validate_binding_proposal(binding, content())
        self.assertIn('q1a', str(ctx.exception))

    def test_unknown_node_reference_is_rejected(self):
        binding = make_binding()
        binding['mapping']['question_nodes'].append({'node_id': 'q9', 'region_ref': 'r1'})
        with self.assertRaises(ValueError) as ctx:
            validate_binding_proposal(binding, content())
        self.assertIn('q9', str(ctx.exception))

    def test_duplicate_node_reference_is_rejected(self):
        binding = make_binding()
        binding['mapping']['question_nodes'] = [{'node_id': 'q1', 'region_ref': 'r1'},
                                                {'node_id': 'q1', 'region_ref': 'r2'}]
        with self.assertRaises(ValueError):
            validate_binding_proposal(binding, content())

    def test_stale_content_revision_is_rejected(self):
        binding = make_binding()
        binding['content_revision'] = 2
        with self.assertRaises(ValueError) as ctx:
            validate_binding_proposal(binding, content())
        self.assertIn('content_revision', str(ctx.exception))


if __name__ == '__main__':
    unittest.main()