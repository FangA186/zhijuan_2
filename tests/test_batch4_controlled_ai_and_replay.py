"""Batch 4 tests: controlled AI node_patch, non-standard Word slot fallback & 10-scenario replay."""
from io import BytesIO
import json
import os
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

from lxml import etree as ET
from reference_code.adapter_contract import RunResult
from services.agent_runtime.contract import AgentRequest, AgentResult
from services.agent_runtime.dsh.prompt import build_instructions
from services.agent_runtime.validation.final_payload import decode_final_payload
from services.draft_first.node_patch import plan_node_patch, uncached_tokens_used
from services.draft_first.validation import node_hashes
from services.draft_first.word_integrity import assert_ooxml_tree_integrity, preorder_node_ids
from services.draft_first.word_inplace.preview_v2 import preview_inplace_word
from services.draft_first.word_inplace.preview_v2.ai_slot_fallback import default_dsh_slot_mapper, validate_slot_mapping
from services.draft_first.word_inplace.preview_v2.markers import PreviewLayoutError
from tools.replay_fault_fixtures import (
    make_gen_job, make_node, make_paper, nonstandard_music_template, run_worker_replay,
)
from tools.replay_fault_recovery import _choice_question_contract, run_replay


def _choice_candidate(q2_text='下列物质属于纯净物的是（ ）。'):
    nodes = [
        make_node('s1', 'section', None, 0, '一、选择题', source_refs=['reference-section:s1']),
        make_node('q1', 'question', 's1', 0, '题1', number_label='1', source_refs=['reference-question:q1']),
        make_node('q1_a', 'option', 'q1', 0, '甲', number_label='A'),
        make_node('q1_b', 'option', 'q1', 1, '乙', number_label='B'),
        make_node('sm1', 'shared_material', 's1', 1, '阅读材料：实验组对比'),
        make_node('q2', 'question', 'sm1', 0, q2_text, number_label='2', source_refs=['reference-question:q2']),
        make_node('q3', 'question', 's1', 2, '题3', number_label='3', source_refs=['reference-question:q3']),
        make_node('q3_a', 'option', 'q3', 0, 'C1', number_label='A'),
        make_node('q3_b', 'option', 'q3', 1, 'C2', number_label='B'),
    ]
    return {'paper': make_paper('九年级化学', nodes), 'scoring_intent': {'target_total_score_x100': 600, 'deferred_issues': []}}


class Batch4ControlledAiAndReplayTests(TestCase):
    def test_node_patch_sends_minimal_slice_and_preserves_other_hashes(self):
        cand = _choice_candidate()
        contract = _choice_question_contract()
        r1 = RunResult(status='SUCCEEDED', payload=cand, provider_request_ids=(), usage={'prompt_tokens': 200}, error_code=None)
        ops = [{'op': 'insert_node', 'node': make_node('q2_a', 'option', 'q2', 0, '蒸馏水', number_label='A')},
               {'op': 'insert_node', 'node': make_node('q2_b', 'option', 'q2', 1, '空气', number_label='B')}]
        r2 = RunResult(status='SUCCEEDED', payload={'summary': '补全q2选项', 'operations': ops}, provider_request_ids=(), usage={'prompt_tokens': 50}, error_code=None)
        before = node_hashes(cand['paper'])
        job, drafts, calls = run_worker_replay(make_gen_job('j-np1', '九年级化学', contract=contract), [r1, r2])
        self.assertEqual(job['status'], 'SUCCEEDED')
        self.assertEqual(drafts.saved_paper['status'], 'EDITABLE_DRAFT')
        self.assertEqual(calls[1]['role'], 'paper_editor')
        slice_ids = {n['node_id'] for n in calls[1]['payload']['document']['nodes']}
        self.assertEqual(slice_ids, {'s1', 'sm1', 'q2'})
        after = node_hashes(drafts.saved_paper)
        for nid in ('s1', 'sm1', 'q1', 'q1_a', 'q1_b', 'q3', 'q3_a', 'q3_b'):
            self.assertEqual(after[nid], before[nid])

    def test_node_patch_rejects_whole_paper_and_sibling_tamper_without_retry(self):
        cand = _choice_candidate()
        contract = _choice_question_contract()
        r1 = RunResult(status='SUCCEEDED', payload=cand, provider_request_ids=(), usage={}, error_code=None)
        for bad_op in (
            [{'op': 'set_title', 'title': '篡改标题'}],
            [{'op': 'replace_text', 'node_id': 'q1', 'text': '改了q1'}],
            [{'op': 'insert_node', 'node': make_node('q1_x', 'option', 'q1', 2, '越界插入', number_label='C')}],
            [{'op': 'delete_node', 'node_id': 'q2'}],
        ):
            r2 = RunResult(status='SUCCEEDED', payload={'operations': bad_op}, provider_request_ids=(), usage={}, error_code=None)
            job, drafts, calls = run_worker_replay(make_gen_job('j-tamper', '九年级化学', contract=contract), [r1, r2])
            self.assertEqual(len(calls), 2)
            self.assertEqual(job['status'], 'SUCCEEDED')
            self.assertEqual(drafts.saved_paper['status'], 'PARTIAL')
            self.assertEqual(next(n['text'] for n in drafts.saved_paper['nodes'] if n['node_id'] == 'q1'), '题1')

    def test_node_patch_unknown_timeout_or_failed_falls_back_cleanly(self):
        cand = _choice_candidate(q2_text='如图所示反应过程。')
        r1 = RunResult(status='SUCCEEDED', payload=cand, provider_request_ids=(), usage={}, error_code=None)
        for status in ('UNKNOWN', 'TIMED_OUT', 'FAILED'):
            r2 = RunResult(status=status, payload={'operations': []}, provider_request_ids=(), usage={}, error_code='TIMEOUT')
            job, drafts, calls = run_worker_replay(make_gen_job('j-unk', '九年级化学'), [r1, r2])
            self.assertEqual(len(calls), 2)
            self.assertEqual(drafts.saved_paper['status'], 'PARTIAL')
            self.assertIsNone(job.get('pending_node_patch'))

    def test_uncached_token_budget_cap_and_single_patch_limit(self):
        cand = _choice_candidate()
        job = make_gen_job('j-cap', '九年级化学')
        job['usage'] = {'j-cap:draft:1': {'prompt_tokens': 5000, 'cacheReadTokens': 4500, 'completion_tokens': 100}}
        self.assertEqual(uncached_tokens_used(job['usage']), 600)
        with patch.dict(os.environ, {'ZHIJUAN_MAX_RECOVERY_UNCACHED_TOKENS': '1000'}):
            self.assertIsNotNone(plan_node_patch(job, cand, '选择题缺少选项：reference-question:q2'))
        with patch.dict(os.environ, {'ZHIJUAN_MAX_RECOVERY_UNCACHED_TOKENS': '600'}):
            self.assertIsNone(plan_node_patch(job, cand, '选择题缺少选项：reference-question:q2'))
        job['node_patch_used'] = True
        self.assertIsNone(plan_node_patch(job, cand, '选择题缺少选项：reference-question:q2'))

    def test_preview_slot_mapping_schema_prompt_and_dsh_decode(self):
        req = AgentRequest(
            task_ref='t1', provider='custom:totokens', model_id='deepseek-chat',
            role='draft_layout_mapper', input_payload={'blocks': []}, schema_name='preview-slot-mapping-v1',
            skill_bundle_hash='h', policy_hash='', max_iterations=1, deadline_utc='2099-01-01T00:00:00Z',
            capability_grant_ref='isolated-draft-first-no-tools',
        )
        prompt = build_instructions(req, {})
        self.assertIn('question_start_indices', prompt)
        valid = {'header_end_index': 2, 'frame_start_index': 7, 'question_start_indices': [3, 5], 'heading_indices': [2]}
        decoded, err = decode_final_payload(req, {'output': json.dumps(valid)})
        self.assertIsNone(err)
        self.assertEqual(decoded, valid)
        _, bad_err = decode_final_payload(req, {'output': json.dumps({**valid, 'extra': 1})})
        self.assertIsNotNone(bad_err)
        with self.assertRaises(PreviewLayoutError):
            validate_slot_mapping({'header_end_index': 3, 'frame_start_index': 7, 'question_start_indices': [5, 4], 'heading_indices': []}, 8)
        with self.assertRaises(PreviewLayoutError):
            validate_slot_mapping({'header_end_index': 3, 'frame_start_index': 7, 'question_start_indices': [4, 7], 'heading_indices': []}, 8)

    def test_nonstandard_word_fallback_toggle_and_extra_draft_questions(self):
        source, base_content, spec = nonstandard_music_template()
        with self.assertRaises(ValueError):
            preview_inplace_word(source, base_content, spec)
        extra_nodes = [*base_content['nodes'], make_node('q3', 'question', 's1', 2, '默写四分音符与八分音符时值比。', number_label='3')]
        bigger_content = make_paper(base_content['title'], extra_nodes)
        mapping = {'header_end_index': 3, 'frame_start_index': 8, 'heading_indices': [3], 'question_start_indices': [4, 6]}
        mock_adapter = Mock()
        mock_adapter.run_stage.return_value = AgentResult(
            status='SUCCEEDED', payload=mapping, provider_request_ids=(), usage={}, error_code=None,
        )
        with patch.dict(os.environ, {'ZHIJUAN_AI_SLOT_FALLBACK': '1'}), \
             patch('services.agent_runtime.dsh.adapter.DshAgentAdapter', return_value=mock_adapter):
            out = preview_inplace_word(source, bigger_content, spec)
        sent = mock_adapter.run_stage.call_args[0][0]
        self.assertEqual(sent.schema_name, 'preview-slot-mapping-v1')
        self.assertNotIn('<w:p', json.dumps(sent.input_payload, ensure_ascii=False))
        with ZipFile(BytesIO(out['docx'])) as pkg:
            root = ET.fromstring(pkg.read('word/document.xml'))
        assert_ooxml_tree_integrity(root, bigger_content)
        marks = root.xpath('.//w:bookmarkStart', namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'})
        self.assertEqual(len(marks), len(preorder_node_ids(bigger_content)))

    def test_dsh_slot_mapper_does_not_retry_on_unknown(self):
        mock_adapter = Mock()
        mock_adapter.run_stage.return_value = AgentResult(
            status='UNKNOWN', payload=None, provider_request_ids=(), usage={}, error_code='NET',
        )
        with patch('services.agent_runtime.dsh.adapter.DshAgentAdapter', return_value=mock_adapter):
            with self.assertRaises(PreviewLayoutError):
                default_dsh_slot_mapper({'blocks': []})
        self.assertEqual(mock_adapter.run_stage.call_count, 1)

    def test_cross_disciplinary_fault_replay_all_10_scenarios(self):
        summary = run_replay()
        self.assertEqual(summary['total'], 10)
        self.assertEqual(summary['passed'], 10)
        self.assertEqual(summary['failed'], 0)
        self.assertEqual(summary['deadlocks'], 0)
        self.assertEqual(summary['auto_replays'], 0)
        self.assertEqual(summary['private_leaks'], 0)
        self.assertEqual(summary['model_calls_live'], 0)
