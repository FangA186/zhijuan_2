"""Unmocked dispatch and terminal CAS checks for the visual repair chain."""
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from tests.test_draft_container_binding import sample
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.layout_review_loop import reviewed_layout, _dispatch
from services.draft_first.layout_worker import run_layout_job
from services.workbench.repository import WorkbenchConflict


class Jobs:
    def __init__(self, job):
        self.job = deepcopy(job)

    def get_by_job_id(self, identifier):
        return deepcopy(self.job)

    def replace(self, job, version):
        assert version == self.job['version'], (version, self.job['version'])
        self.job = {**deepcopy(job), 'version': version + 1}
        return deepcopy(self.job)


class StrictDrafts:
    """Mirror repository_layout.finish_layout's RUNNING/version CAS."""

    def __init__(self, jobs):
        self.jobs = jobs
        self.finished = None

    def finish_layout(self, job, status, error, result=None):
        latest = self.jobs.job
        if latest['status'] != 'RUNNING' or latest['version'] != job['version']:
            raise WorkbenchConflict('版式任务已变化；迟到结果未应用')
        latest.update(status=status, error=error, result=result)
        self.finished = {'status': status, 'error': error, 'result': result,
                         'job_version': job['version'], 'latest_version': latest['version']}
        self.jobs.job = {**latest, 'version': latest['version'] + 1}


class Runtime:
    def __init__(self, payload=None, status='SUCCEEDED'):
        self.calls = []
        self.payload = payload
        self.status = status

    def run(self, job, workbench, user_text, emit, cancel):
        self.calls.append(job['active_request']['task_ref'])
        return SimpleNamespace(status=self.status, payload=self.payload,
                               usage={'prompt_tokens': 3, 'completion_tokens': 2,
                                      'total_tokens': 5, 'runs': 1}, error_code=None)


PASS_PAYLOAD = {'status': 'PASS', 'issues': [], 'source_pages_checked': [1],
                'output_pages_checked': [1], 'tool_edits': [],
                'tool_audit': {'calls': [], 'layout_file_written': False,
                               'workspace_confined': True}}


class Chain(TestCase):
    def build(self, job=None):
        raw, content, proposal = sample()
        content['revision'] = 1
        compiled = compile_container_binding(raw, content, proposal)
        job = job or {'job_id': 'j', 'session_id': 's', 'status': 'RUNNING',
                      'version': 1, 'input': {'content': content, 'source': {'storage_key': 'source'}},
                      'attempts': [], 'usage': {}, 'repair_rounds': 0, 'visual_review': {}}
        jobs = Jobs(job)
        drafts = StrictDrafts(jobs)
        output = {'compiled': compiled, 'previews': [],
                  'quality': {'status': 'PASS', 'issues': []},
                  'candidate_sha256': 'a' * 64, 'review_pdf_bytes': {}}

        def update(**values):
            return jobs.replace({**jobs.job, **values}, jobs.job['version'])
        return job, content, compiled, jobs, drafts, output, update

    def test_dispatch_uses_enclosing_job_and_really_calls_runtime(self):
        job, content, _, jobs, _, _, update = self.build()
        runtime = Runtime(payload={})
        dispatch = _dispatch(job, {'content': content}, runtime, update,
                             lambda event: None, jobs, 'j')
        result = dispatch({'probe': True})
        self.assertEqual(runtime.calls, ['j:draft:1'])
        self.assertEqual(result.status, 'SUCCEEDED')
        self.assertEqual(jobs.job['attempts'][-1]['status'], 'SUCCEEDED')
        self.assertIn('j:draft:1', jobs.job['usage'])

    def test_full_chain_finishes_with_the_current_job_version(self):
        job, content, compiled, jobs, drafts, output, update = self.build()
        runtime = Runtime(payload=PASS_PAYLOAD)
        with patch('services.draft_first.layout_review_inputs._page_count',
                   side_effect=[1, 1]), patch(
                'services.draft_first.layout_visual_review.build_vision_inputs',
                return_value=[]):
            reviewed_layout(job, {'content': content}, b'', compiled, output,
                            SimpleNamespace(root=None), runtime, update,
                            lambda event: None, jobs, 'j', drafts)
        self.assertEqual(runtime.calls, ['j:draft:1'])
        self.assertEqual(drafts.finished['status'], 'COMPLETED')
        self.assertEqual(drafts.finished['job_version'], drafts.finished['latest_version'])
        self.assertEqual(jobs.job['visual_review']['status'], 'PASS')
        self.assertEqual(jobs.job['version'], 7)  # 2 persist + 2 dispatch + proposal + finish


class NoModelRebuild(TestCase):
    def test_unauthorized_rebuild_reuses_mapping_and_pauses_without_a_call(self):
        raw, content, proposal = sample()
        content['revision'] = 1
        compiled = compile_container_binding(raw, content, proposal)
        job = {'job_id': 'j', 'session_id': 's', 'status': 'QUEUED', 'version': 1,
               'input': {'content': content, 'skip_visual_review': True,
                         'source': {'storage_key': 'k', 'sha256': sha256(b'').hexdigest()}},
               'attempts': [], 'usage': {}, 'repair_rounds': 2, 'repair_limit': 2}
        jobs = Jobs(job)
        drafts = StrictDrafts(jobs)
        output = {'compiled': compiled, 'previews': [],
                  'quality': {'status': 'PASS', 'issues': []},
                  'candidate_sha256': 'a' * 64, 'review_pdf_bytes': {}}
        runtime = Runtime()
        with patch('services.draft_first.layout_worker._prepare_binding',
                   return_value=compiled), patch(
                'services.draft_first.layout_worker._build_preview',
                side_effect=lambda *args: deepcopy(output)), patch(
                'services.draft_first.layout_worker.DraftRepository',
                lambda *args: drafts), patch(
                'services.draft_first.layout_worker.TemplateFileStore',
                lambda: SimpleNamespace(read=lambda key: b'')):
            run_layout_job('j', repository=jobs, runtime=runtime)
        self.assertEqual(runtime.calls, [])
        self.assertEqual(drafts.finished['status'], 'PAUSED')
        self.assertEqual(jobs.job['visual_review']['applied_repair_rounds'], 2)
        self.assertIs(jobs.job['visual_review']['can_continue'], True)
        self.assertIn('tokens', jobs.job['visual_review']['blocked_reason'])
