"""Exercise difficulty quotas, reference identities, and the offline draft worker."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from services.draft_first.difficulty_plan import difficulty_plan, reference_slots, review_input
from services.draft_first.reference_contract import validate_reference_contract
from services.draft_first.worker import _role_payload, run_draft_job
from tests.draft_fixture import node, paper_document
from tests.test_draft_worker import job


DISTRIBUTION = {'basic': 50, 'medium': 30, 'advanced': 20}


def generation_job():
    current = job('draft_generation')
    current['status'] = 'QUEUED'
    current['input']['spec']['difficulty_distribution'] = DISTRIBUTION
    return current


def authored():
    paper = paper_document()
    paper['nodes'] = [
        node('s', 'section', None, 0, '测试'),
        node('q3', 'question', 's', 2, '根据三个条件推断 ____'),
        node('q2', 'question', 'mat', 0, '换算长度 ____'),
        node('sub', 'subquestion', 'q1', 0, '写出名称 ____'),
        node('q1', 'question', 's', 0, '观察并填写'),
        node('mat', 'shared_material', 's', 1, '常见单位'),
    ]
    return {'paper': paper, 'scoring_intent': {'deferred_issues': [], 'target_total_score_x100': None}}


def classified(levels):
    return {'status': 'PASS', 'issues': [], 'difficulty_assessments': [
        {'node_id': f'q{i}', 'level': level, 'evidence': '题面要求的认知操作'}
        for i, level in enumerate(levels, 1)
    ]}


class GenerationDifficultyTests(TestCase):
    def test_largest_remainder_and_tie_order(self):
        plan = difficulty_plan({'difficulty_distribution': DISTRIBUTION}, 10)
        self.assertEqual(plan['counts'], {'basic': 5, 'medium': 3, 'advanced': 2})
        self.assertEqual(plan['slots'][-1], {'position': 10, 'level': 'advanced'})
        plan = difficulty_plan({'difficulty_distribution': DISTRIBUTION}, 3)
        self.assertEqual(plan['counts'], {'basic': 1, 'medium': 1, 'advanced': 1})
        plan = difficulty_plan({'difficulty_distribution': {'basic': 50, 'medium': 50, 'advanced': 0}}, 1)
        self.assertEqual(plan['slots'], [{'position': 1, 'level': 'basic'}])

    def test_reference_tree_drives_group_identity_and_count(self):
        current = generation_job()
        frozen = current['input']
        refs = ['reference-question:' + id_ for id_ in ('a', 'b', 'c', 'd')]
        frozen['structure']['sections'] = [{'id': 's', 'questions': [
            {'id': 'parent', 'children': [{'id': 'a'}, {'id': 'b'}]}, {'id': 'c'}, {'id': 'd'},
        ]}]
        frozen['spec']['content_outline'] = {'reference_contract': [
            {'ref': 'reference-section:s', 'questions': [{'ref': ref} for ref in refs]},
        ]}
        self.assertEqual(reference_slots(frozen), [refs[:2], refs[2:3], refs[3:]])
        plan = _role_payload(current)[1]['difficulty_plan']
        self.assertEqual(len(plan['slots']), 3)
        paper = authored()['paper']
        self.assertRaisesRegex(ValueError, '参考卷', review_input, current, paper, plan)
        paper['nodes'].append(node('sub2', 'subquestion', 'q1', 1, '比较 ____'))
        ids = {'s': ['reference-section:s'], 'sub': refs[:1], 'sub2': refs[1:2],
               'q2': refs[2:3], 'q3': refs[3:]}
        for question in paper['nodes']:
            question['source_refs'] = ids.get(question['node_id'], [])
        for question in frozen['spec']['content_outline']['reference_contract'][0]['questions']:
            question['number_label'] = None
        validate_reference_contract(paper, frozen['spec']['content_outline']['reference_contract'])
        self.assertEqual(review_input(current, paper, plan)['top_level_question_ids'], ['q1', 'q2', 'q3'])

    def run_worker(self, outputs):
        current = generation_job()
        jobs = Mock()
        jobs.get_by_job_id.side_effect = lambda _: deepcopy(current)

        def replace(snapshot, version):
            self.assertEqual(version, current['version'])
            next_state = deepcopy(snapshot)
            current.clear()
            current.update(next_state, version=version + 1)
            return deepcopy(current)

        jobs.replace.side_effect = replace
        runtime, drafts = Mock(), Mock()
        runtime.run.side_effect = [
            SimpleNamespace(status='SUCCEEDED', payload=output, usage={}, error_code=None)
            for output in outputs
        ]
        with patch('services.draft_first.worker.DraftRepository', return_value=drafts):
            run_draft_job('j1', repository=jobs, runtime=runtime)
        requests = [call.args[0]['active_request'] for call in runtime.run.call_args_list]
        return current, drafts, requests

    def test_generation_completes_immediately_without_a_review_call(self):
        current, drafts, requests = self.run_worker([authored()])
        self.assertEqual([request['role'] for request in requests], ['draft_author'])
        plan = requests[0]['payload']['difficulty_plan']
        self.assertEqual(plan['distribution'], DISTRIBUTION)
        if 'counts' in plan:
            self.assertEqual(plan['counts'], {'basic': 1, 'medium': 1, 'advanced': 1})
        drafts.complete_generation.assert_called_once()
        paper = drafts.complete_generation.call_args.args[1]
        self.assertEqual(paper['status'], 'EDITABLE_DRAFT')
        drafts.finish_job.assert_not_called()

    def test_delivery_mode_is_not_part_of_the_author_request(self):
        payloads = []
        for mode in ('separate', 'combined', 'paper_only'):
            current = generation_job()
            current['input']['spec']['paper_delivery'] = {
                'mode': mode, 'answer_template': {'asset_id': 'a1'}, 'combined_reference_id': 'f1'}
            role, payload = _role_payload(current)
            self.assertEqual(role, 'draft_author')
            self.assertNotIn('paper_delivery', payload['spec'])
            payloads.append(payload)
        self.assertEqual(payloads[0], payloads[1])
        self.assertEqual(payloads[1], payloads[2])

    def test_invalid_output_is_repaired_then_published(self):
        broken = {'paper': {'nodes': []}, 'scoring_intent': {'deferred_issues': []}}
        _, drafts, requests = self.run_worker([broken, authored()])
        self.assertEqual([request['role'] for request in requests], ['draft_author', 'draft_author'])
        self.assertIn('validation_issues', requests[1]['payload'])
        drafts.complete_generation.assert_called_once()

    def test_repeated_invalid_output_pauses_without_rewriting(self):
        broken = {'paper': {'nodes': []}, 'scoring_intent': {'deferred_issues': []}}
        _, drafts, _requests = self.run_worker([broken, broken])
        drafts.complete_generation.assert_not_called()
        self.assertEqual(drafts.finish_job.call_args.args[1], 'PAUSED')

