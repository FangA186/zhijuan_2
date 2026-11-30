"""Pure worker payload contracts; no model or database access."""
import unittest
from tests.draft_fixture import paper_document, scoring_plan
from services.draft_first.worker import _checked_payload, _role_payload


def job(kind, request=None, document=None, scoring=None, validation_error=None):
    if kind == 'draft_generation':
        frozen = {'spec': {}, 'sources': [], 'catalogue': {'u1': {'id': 'u1', 'title': '单元'}},
                  'structure': {'sections': []}}
        input_payload = frozen
    else:
        input_payload = {'request': request or {}, 'document': document or paper_document(),
                         'scoring': scoring, 'spec': {'layout_preferences': {'source': 'standard_draft_v1'}},
                         'sources': []}
    data = {'job_id': 'j1', 'job_kind': kind, 'status': 'RUNNING', 'version': 1,
            'attempts': [], 'usage': {}, 'candidate': None, 'validation_error': validation_error,
            'seen_candidates': [], 'repair_stalls': 0, 'input': input_payload}
    return data


class DraftWorkerContractTests(unittest.TestCase):
    def test_role_payload_for_generation_operation_and_review(self):
        self.assertEqual(_role_payload(job('draft_generation'))[0], 'draft_author')
        self.assertEqual(_role_payload(job('draft_review'))[0], 'paper_reviewer')
        self.assertEqual(_role_payload(job('draft_paper_operation',
            {'intent': 'SCORING'}))[0], 'scoring_planner')
        self.assertEqual(_role_payload(job('draft_paper_operation',
            {'intent': 'ASK'}))[0], 'paper_editor')

    def test_ask_rejects_writes_and_unknown_citations(self):
        doc = paper_document()
        base = job('draft_paper_operation', {'intent': 'ASK', 'target_node_ids': ['q1']}, doc)
        checked = _checked_payload(base, {'answer': '这是回答', 'citations': ['q1', 'p1']})
        self.assertIn('answer', checked)
        with self.assertRaises(ValueError):
            _checked_payload(base, {'answer': 'x', 'citations': ['missing']})
        with self.assertRaises(ValueError):
            _checked_payload(base, {'answer': 'x', 'citations': [], 'operations': [{}]})

    def test_modify_binds_authorized_targets_and_computes_diff(self):
        doc = paper_document()
        base = job('draft_paper_operation', {'intent': 'MODIFY', 'target_node_ids': ['q1'],
            'base_content_revision': 1, 'base_scoring_revision': 0}, doc)
        result = _checked_payload(base, {'summary': '改题干',
            'operations': [{'op': 'replace_text', 'node_id': 'q1', 'text': '新的题干'}]})
        self.assertEqual(result['intent'], 'MODIFY')
        self.assertEqual(result['target_node_ids'], ['q1'])
        self.assertTrue(any(entry['op'] == 'replace_text' for entry in result['diff']))

    def test_scoring_binds_content_and_allocates_revision(self):
        doc = paper_document()
        base = job('draft_paper_operation', {'intent': 'SCORING',
            'base_content_revision': 1, 'base_scoring_revision': 0}, doc, scoring=scoring_plan())
        result = _checked_payload(base, scoring_plan())
        self.assertEqual(result['revision'], 2)
        self.assertEqual(result['content_revision'], 1)

    def test_review_rejects_unknown_nodes(self):
        base = job('draft_review', document=paper_document())
        self.assertEqual(_checked_payload(base, {'status': 'REVIEW', 'issues': []})['status'], 'REVIEW')
        with self.assertRaises(ValueError):
            _checked_payload(base, {'status': 'REVIEW', 'issues': [
                {'issue_id': 'i1', 'severity': 'MAJOR', 'node_ids': ['missing'],
                 'message': 'x', 'evidence': 'e', 'suggestion': 's'}]})


if __name__ == '__main__':
    unittest.main()
