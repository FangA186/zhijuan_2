"""Batch 3 regressions: header normalization, external candidate store, PARTIAL fallback & 403 split."""
from copy import deepcopy
import json
import os
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, build_opener

from reference_code.adapter_contract import RunResult
from services.agent_runtime.dsh.provider_proxy import NoRedirect, ProviderProxy
from services.agent_runtime.dsh.terminal_failure import resolve_terminal_error, terminal_failure_code
from services.agent_runtime.failure_messages import failure_message
from services.draft_first.candidate_store import load_candidate
from services.draft_first.generation_validation import check_generation
from services.draft_first.validation import DraftValidationError
from services.draft_first.worker import run_draft_job
from tests.draft_fixture import node, paper_document
from tests.test_draft_worker import job as base_job
from tools.live_budget_http_diagnostics import public_rejection_payload


def _gen_job(contract=None):
    current = base_job('draft_generation')
    current['status'] = 'QUEUED'
    current['input']['spec'] = {
        'title': '三年级语文期中练习',
        'layout_preferences': {'source': 'template'},
        **({'content_outline': {'reference_contract': contract}} if contract else {}),
    }
    return current


def _run_worker_with_dir(tmpdir, outputs, contract=None):
    current = _gen_job(contract=contract)
    jobs = Mock()
    jobs.get_by_job_id.side_effect = lambda _: deepcopy(current)

    def replace(snapshot, version):
        next_state = deepcopy(snapshot)
        current.clear()
        current.update(next_state, version=version + 1)
        return deepcopy(current)

    jobs.replace.side_effect = replace
    runtime, drafts = Mock(), Mock()
    runtime.run.side_effect = list(outputs)
    with patch.dict(os.environ, {'ZHIJUAN_DRAFT_CANDIDATE_DIR': tmpdir}), \
         patch('services.draft_first.worker.DraftRepository', return_value=drafts):
        run_draft_job('j1', repository=jobs, runtime=runtime)
    return current, drafts, runtime


class Batch3GenerationAndGatewayTests(TestCase):
    def test_top_level_headers_and_notices_strip_safely_without_private_bypass(self):
        job = _gen_job()
        sec = lambda idx, text: node('s1', 'section', None, idx, text)
        q1 = {**node('q1', 'question', 's1', 0, '看拼音写词语'), 'number_label': '1'}
        a1 = node('a1', 'answer_space', 'q1', 0, '____\n____')
        cand_a = {
            'paper': {**paper_document(), 'title': '三年级语文期中练习', 'nodes': [
                node('h_title', 'paragraph', None, 0, '三年级语文期中练习'),
                node('h_bar', 'paragraph', None, 1, '班级：____ 姓名：____ 学号：____ 得分：____'),
                sec(2, '一、积累与运用'), q1, a1,
            ]},
            'scoring_intent': {'deferred_issues': [], 'target_total_score_x100': None},
        }
        cand_b = {
            'paper': {**paper_document(), 'title': '三年级语文期中练习', 'nodes': [
                node('h_notice', 'paragraph', None, 0, '温馨提示：考试时间90分钟，满分100分，请认真审题。'),
                sec(1, '一、阅读理解'), q1, a1,
            ]},
            'scoring_intent': {'deferred_issues': [], 'target_total_score_x100': None},
        }
        for cand, count, expected_sec in ((cand_a, 2, '一、积累与运用'), (cand_b, 1, '一、阅读理解')):
            checked = check_generation(job, cand)
            self.assertEqual(len(checked['stripped_top_notes']), count)
            roots = [n for n in checked['paper']['nodes'] if n['parent_id'] is None]
            self.assertEqual([r['node_id'] for r in roots], ['s1'])
            self.assertEqual(roots[0]['order'], 0)
            self.assertEqual(roots[0]['text'], expected_sec)

        leaked = deepcopy(cand_a)
        leaked['paper']['nodes'][1]['text'] = '班级：一班 参考答案：略'
        with self.assertRaisesRegex(DraftValidationError, 'private marker'):
            check_generation(job, leaked)

        prose_root = deepcopy(cand_a)
        prose_root['paper']['nodes'][1]['text'] = '春天到了，风轻轻吹过河岸。'
        with self.assertRaisesRegex(DraftValidationError, 'section roots'):
            check_generation(job, prose_root)

    def test_external_store_same_error_stop_and_preserve_prior_candidate_on_failure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            bad1 = {'paper': {**paper_document(), 'nodes': [
                node('s1', 'section', None, 0, '一'), node('q1', 'question', 'bad_parent', 0, '题1')]},
                'scoring_intent': {'deferred_issues': []}}
            bad2 = {'paper': {**paper_document(), 'nodes': [
                node('s1', 'section', None, 0, '一'), node('q1', 'question', 'bad_parent', 0, '题2')]},
                'scoring_intent': {'deferred_issues': []}}
            out1 = RunResult('SUCCEEDED', bad1, (), {'total_tokens': 10}, None)
            out2 = RunResult('SUCCEEDED', bad2, (), {'total_tokens': 10}, None)
            out3 = RunResult('SUCCEEDED', bad2, (), {'total_tokens': 10}, None)
            job, drafts, runtime = _run_worker_with_dir(tmpdir, [out1, out2, out3])
            self.assertEqual(runtime.run.call_count, 2)
            self.assertIsNone(job['candidate'])
            self.assertIn('storage_key', job['candidate_ref'])
            with patch.dict(os.environ, {'ZHIJUAN_DRAFT_CANDIDATE_DIR': tmpdir}):
                self.assertEqual(load_candidate(job), bad2)
            drafts.complete_generation.assert_not_called()

            fail = RunResult('FAILED', None, (), {'total_tokens': 5}, 'DSH_PROVIDER_BALANCE_INSUFFICIENT')
            job2, drafts2, rt2 = _run_worker_with_dir(tmpdir, [out1, fail])
            self.assertEqual(rt2.run.call_count, 2)
            drafts2.finish_job.assert_called_once()
            self.assertEqual(drafts2.finish_job.call_args.args[1], 'FAILED')
            self.assertIn('余额不足', drafts2.finish_job.call_args.args[2])
            self.assertIsNone(job2['candidate'])
            with patch.dict(os.environ, {'ZHIJUAN_DRAFT_CANDIDATE_DIR': tmpdir}):
                self.assertEqual(load_candidate(job2), bad1)

    def test_safe_candidate_downgrades_to_partial_while_unsafe_never_does(self):
        contract = [{'ref': 'reference-section:s', 'title': '选择', 'questions': [
            {'ref': 'reference-question:rq1', 'number_label': '1', 'kind': 'single_choice'},
            {'ref': 'reference-question:rq2', 'number_label': '2', 'kind': 'single_choice'},
        ]}]
        cand = {
            'paper': {**paper_document(), 'nodes': [
                dict(node('s', 'section', None, 0, '选择'), source_refs=['reference-section:s']),
                dict(node('q1', 'question', 's', 0, '选正确项'), number_label='1', source_refs=['reference-question:rq1']),
                dict(node('q1a', 'option', 'q1', 0, '甲'), number_label='A'),
                dict(node('q1b', 'option', 'q1', 1, '乙'), number_label='B'),
            ]},
            'scoring_intent': {'deferred_issues': [], 'target_total_score_x100': None},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            outs = [RunResult('SUCCEEDED', cand, (), {}, None), RunResult('SUCCEEDED', cand, (), {}, None)]
            _, drafts, runtime = _run_worker_with_dir(tmpdir, outs, contract=contract)
            self.assertEqual(runtime.run.call_count, 2)
            drafts.complete_generation.assert_called_once()
            saved_paper = drafts.complete_generation.call_args.args[1]
            self.assertEqual(saved_paper['status'], 'PARTIAL')
            self.assertTrue(any('reference-question:rq2' in msg for msg in saved_paper['completeness_issues']))

            unsafe = deepcopy(cand)
            unsafe['paper']['nodes'][1]['text'] = '选正确项 参考答案：A'
            outs2 = [RunResult('SUCCEEDED', unsafe, (), {}, None), RunResult('SUCCEEDED', unsafe, (), {}, None)]
            _, drafts2, _ = _run_worker_with_dir(tmpdir, outs2, contract=contract)
            drafts2.complete_generation.assert_not_called()
            self.assertEqual(drafts2.finish_job.call_args.args[1], 'PAUSED')

    def test_403_quota_vs_provider_auth_vs_local_proxy_auth_classification(self):
        self.assertEqual(terminal_failure_code('error', {'error': {'status': 401, 'code': 'authentication_error'}}),
                         'DSH_PROVIDER_AUTH_FAILED')
        quota_code = terminal_failure_code('error', {'error': {
            'status': 403, 'code': 'insufficient_quota', 'message': 'You exceeded your current quota',
        }})
        self.assertEqual(quota_code, 'DSH_PROVIDER_BALANCE_INSUFFICIENT')
        self.assertIn('余额不足', failure_message(quota_code, ''))

        body_bytes = public_rejection_payload(True, 403, 'insufficient_quota', 'invalid_request_error')
        parsed = json.loads(body_bytes.decode())
        self.assertEqual(parsed, {'error': 'upstream_rejected', 'upstream_status': 403,
                                  'provider_error_code': 'insufficient_quota',
                                  'provider_error_type': 'invalid_request_error'})
        wrapped = terminal_failure_code('error', {'error': {'status': 502, 'message': body_bytes.decode()}})
        self.assertEqual(wrapped, 'DSH_PROVIDER_BALANCE_INSUFFICIENT')

        proxy = ProviderProxy('http://127.0.0.1:1', 'up-key', 9999999999.0)
        self.addCleanup(proxy.close)
        req = Request(proxy.url + '/v1/messages', data=b'{}',
                      headers={'x-api-key': 'wrong', 'Content-Type': 'application/json'}, method='POST')
        with self.assertRaises(HTTPError) as ctx:
            build_opener(NoRedirect()).open(req, timeout=3)
        self.assertEqual(ctx.exception.code, 403)
        err_payload = json.loads(ctx.exception.read().decode())
        ctx.exception.close()
        self.assertEqual(err_payload['error']['code'], 'local_proxy_auth_failed')
        local_code = terminal_failure_code('error', {'error': {'status': 403, **err_payload['error']}})
        self.assertEqual(local_code, 'DSH_LOCAL_PROXY_AUTH_FAILED')
        self.assertEqual(
            resolve_terminal_error('error', SimpleNamespace(terminal_error_code='DSH_PROVIDER_AUTH_FAILED'),
                                   SimpleNamespace(provider_proxy=proxy)),
            'DSH_LOCAL_PROXY_AUTH_FAILED',
        )
        self.assertIn('本地模型代理鉴权失败', failure_message(local_code, ''))
