"""All generated public atoms must fit the frozen source bijection, without dropping extras."""
import copy
import unittest
from unittest.mock import Mock
from services.reference_layout.native_public_shapes import direct_component_paths
from services.reference_layout.native_semantics_diagnostics import semantic_diagnostics
from services.exam.student_generation_input import component_shape_matches
from services.api.native_result_revision import save_native_result_revision
from services.exam.question_revisions import content_hash
from tests.test_student_generation import PUBLIC


def shape_slot(public):
    return {'native_content_requirements': [{'component_path': p, 'type': 'text',
        'source_container': 'inline', 'capacity_policy': 'preserve_container_no_truncation'}
        for p in sorted(direct_component_paths(public))]}


class ExactClosureTests(unittest.TestCase):
    def test_exact_public_node_passes_but_extra_even_blank_paragraphs_fail(self):
        public = copy.deepcopy(PUBLIC); slot = shape_slot(public)
        self.assertTrue(component_shape_matches(public, slot))
        public['prompt'].append({'type': 'text', 'text': 'EXTRA_SECRET'})
        self.assertFalse(component_shape_matches(public, slot))
        diagnostics = semantic_diagnostics(public, slot)
        self.assertTrue(any(x['reason'] == 'UNMAPPED_COMPONENT' for x in diagnostics))
        self.assertNotIn('EXTRA_SECRET', str(diagnostics))
        public['prompt'][-1]['text'] = ''
        self.assertFalse(component_shape_matches(public, slot))

    def test_extra_options_or_table_cells_are_not_silently_ignored(self):
        public = copy.deepcopy(PUBLIC); slot = shape_slot(public)
        public['options'].append({'id': 'EXTRA', 'content': [{'type': 'text', 'text': 'x'}]})
        self.assertFalse(component_shape_matches(public, slot))
        table = {**copy.deepcopy(PUBLIC), 'options': [],
            'prompt': [{'type': 'table', 'headers': ['A', 'B'], 'rows': [['x', 'y']]}]}
        slot = shape_slot(table)
        self.assertTrue(component_shape_matches(table, slot))
        table['prompt'][0]['rows'][0].append('')
        self.assertFalse(component_shape_matches(table, slot))

    def test_unfrozen_non_native_nodes_keep_existing_behavior(self):
        self.assertTrue(component_shape_matches(copy.deepcopy(PUBLIC), {}))


class NativeRevisionTests(unittest.TestCase):
    def fixture(self):
        candidate = {'public': copy.deepcopy(PUBLIC)}; sha = content_hash(candidate)
        job = {'job_id': 'j', 'generation_mode': 'student_only', 'spec_snapshot': {'generation_mode': 'student_only'},
            'native_shape_repairs': [{'prior_results': [{'slot_id': 's1', 'prior_revision': 1, 'prior_result_hash': sha}]}]}
        target = {'slot_id': 's1', 'replacement_result_revision': 2, 'prior_result_hash': sha,
                  'native_revision_feedback': {'checks': []}}
        conn = Mock(); conn.execute.side_effect = [Mock(fetchone=Mock(return_value=(candidate, 1))),
            Mock(fetchone=Mock(return_value=(sha,))), Mock(rowcount=1)]
        return job, target, candidate, conn

    def test_old_archive_required_and_result_revision_advances_without_history_mutation(self):
        job, target, candidate, conn = self.fixture()
        save_native_result_revision(conn, job, target, candidate, {'overall_status': 'REVIEW'})
        self.assertNotIn('replacement_result_revision', target)
        self.assertEqual(conn.execute.call_count, 3)
        self.assertIn('revision=%s', conn.execute.call_args.args[0])
        self.assertEqual(conn.execute.call_args.args[1][2], 2)
        self.assertNotIn('DELETE', str(conn.execute.call_args_list))

    def test_wrong_hash_missing_archive_or_authorization_cannot_overwrite(self):
        for bad in ('hash', 'archive', 'authorization'):
            job, target, candidate, conn = self.fixture()
            if bad == 'hash': target['prior_result_hash'] = '0' * 64
            if bad == 'archive': conn.execute.side_effect = [Mock(fetchone=Mock(return_value=(candidate, 1))), Mock(fetchone=Mock(return_value=None))]
            if bad == 'authorization': job['native_shape_repairs'] = []
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                save_native_result_revision(conn, job, target, candidate, {})
            self.assertTrue(all(not c.args[0].startswith('UPDATE') for c in conn.execute.call_args_list))


if __name__ == '__main__': unittest.main()
