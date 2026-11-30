"""Tests for layout_override_store, Option 1B canonical auto-review loop, and runner safety."""
from hashlib import sha256
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from services.agent_runtime.contract import AgentResult
from services.draft_first.layout_override_store import public_layout_override, read_layout_override
from services.draft_first.layout_review_canonical import reviewed_canonical_layout
from services.word_layout_agent.runner import run_word_layout_agent
from tests.test_word_layout_agent_mcp import make_sample_docx, sample_content

DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


class WordLayoutOverrideAndLoopTests(unittest.TestCase):
    def test_layout_override_store_revision_and_hash_guards(self):
        data = b'PK\x03\x04dummy-docx'
        digest = sha256(data).hexdigest()
        store = SimpleNamespace(read=lambda k: data if k == 'k1' else b'tampered')
        state = {'draft_first_layout_override': {
            'storage_key': 'k1', 'sha256': digest, 'content_revision': 2,
            'scoring_revision': 0, 'layout_revision': 3, 'summary': '优化间距', 'updated_at': '2026-11-20T00:00:00Z',
        }}
        self.assertEqual(read_layout_override(state, 2, 0, store), data)
        self.assertIsNone(read_layout_override(state, 3, 0, store))
        self.assertIsNone(read_layout_override(state, 2, 1, store))
        self.assertEqual(public_layout_override(state, 2, 0)['layout_revision'], 3)
        tampered = {'draft_first_layout_override': {**state['draft_first_layout_override'], 'storage_key': 'bad'}}
        self.assertIsNone(read_layout_override(tampered, 2, 0, store))

    def test_canonical_option_1b_unknown_becomes_reconciling(self):
        finished = {}
        drafts = SimpleNamespace(finish_layout=lambda job, status, error, result=None: finished.update(status=status, error=error, result=result))
        job = {'session_id': 's1', 'repair_rounds': 0, 'status': 'RUNNING'}
        jobs = SimpleNamespace(get_by_job_id=lambda _id: {'status': 'RUNNING'})
        content = sample_content()
        raw = make_sample_docx(content)
        output = {
            'candidate_sha256': sha256(raw).hexdigest(),
            'quality': {'status': 'PASS', 'issues': []},
            'previews': [{'media_type': DOCX_MIME, 'storage_key': 'w1', 'sha256': sha256(raw).hexdigest()}],
        }
        mem_store = SimpleNamespace(read=lambda _k: raw, save=lambda _d, _n, b: {'media_type': DOCX_MIME, 'storage_key': 'w2', 'sha256': sha256(b).hexdigest()})
        with patch('services.draft_first.layout_review_canonical.run_word_layout_agent', return_value={
            'status': 'UNKNOWN', 'docx': raw, 'changed': False, 'summary': '待核对', 'issues': [], 'usage': {},
        }):
            reviewed_canonical_layout(
                job, {'content': content, 'spec': {}}, raw, {'strategy': 'canonical_student_word_v1'},
                dict(output), mem_store, None, lambda **kw: {**job, **kw}, lambda _e: None, jobs, 'j1', drafts,
            )
        self.assertEqual(finished['status'], 'RECONCILING')

    def test_canonical_option_1b_fixed_rebuilds_pdf_and_completes(self):
        finished = {}
        drafts = SimpleNamespace(finish_layout=lambda job, status, error, result=None: finished.update(status=status, error=error, result=result))
        job = {'session_id': 's1', 'repair_rounds': 0, 'status': 'RUNNING'}
        jobs = SimpleNamespace(get_by_job_id=lambda _id: {'status': 'RUNNING'})
        content = sample_content()
        raw = make_sample_docx(content)
        repaired = raw + b'\x00'
        output = {
            'candidate_sha256': sha256(raw).hexdigest(),
            'quality': {'status': 'PASS', 'issues': []},
            'previews': [{'media_type': DOCX_MIME, 'storage_key': 'w1', 'sha256': sha256(raw).hexdigest()}],
        }
        mem_store = SimpleNamespace(read=lambda _k: raw, save=lambda _d, _n, b: {'media_type': DOCX_MIME, 'storage_key': 'w2', 'sha256': sha256(b).hexdigest()})
        new_output = {**output, 'candidate_sha256': sha256(repaired).hexdigest(), 'review_pdf_bytes': {}}
        with patch('services.draft_first.layout_review_canonical.run_word_layout_agent', return_value={
            'status': 'FIXED', 'docx': repaired, 'changed': True, 'summary': '已消除大题间半栏留白',
            'issues': [], 'usage': {'total_tokens': 120}, 'tool_audit': {'calls': []},
        }), patch('services.draft_first.layout_review_canonical.convert_and_check_pdf', return_value=new_output):
            reviewed_canonical_layout(
                job, {'content': content, 'spec': {}}, raw, {'strategy': 'canonical_student_word_v1'},
                dict(output), mem_store, None, lambda **kw: {**job, **kw}, lambda _e: None, jobs, 'j1', drafts,
            )
        self.assertEqual(finished['status'], 'COMPLETED')
        self.assertEqual(finished['result']['visual_review']['status'], 'PASS')
        self.assertEqual(finished['result']['visual_review']['applied_repair_rounds'], 1)
        self.assertEqual(finished['result']['candidate_sha256'], sha256(repaired).hexdigest())

    def test_runner_returns_unknown_without_retry(self):
        content = sample_content()
        raw = make_sample_docx(content)
        calls = []

        class UnknownAdapter:
            default_model = 'gpt-6-astra'

            def run_stage(self, req, emit, cancel):
                calls.append(req.task_ref)
                return AgentResult('UNKNOWN', None, (), {}, 'DSH_TERMINAL_UNKNOWN')

        with patch('services.word_layout_agent.runner.render_docx_pages', return_value={'page_count': 1, 'columns': 2, 'pages': [], 'warnings': []}):
            res = run_word_layout_agent(raw, raw, content, {}, mode='auto_review', adapter=UnknownAdapter())
        self.assertEqual(res['status'], 'UNKNOWN')
        self.assertFalse(res['changed'])
        self.assertEqual(len(calls), 1)


if __name__ == '__main__':
    unittest.main()
