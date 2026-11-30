"""Safety release identity invalidates old previews without rewriting history."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from services.draft_first.layout_state import public_layout
from services.draft_first.word_inplace import RENDERER


class Connection:
    def __init__(self, job):
        self.job = job

    def execute(self, *_):
        return self

    def fetchone(self):
        return (self.job,)


class PreviewVersion(TestCase):
    def project(self, renderer):
        job = {'job_id': 'old', 'status': 'COMPLETED', 'error': None,
               'input': {'format': 'word', 'content': {'revision': 1}, 'spec': {}},
               'result': {'compiled': {'renderer': renderer},
                          'quality': {'status': 'REVIEW', 'checks_id': 'word_only'},
                          'previews': [{'media_type': 'application/docx', 'sha256': 'old-bytes'}]}}
        before = deepcopy(job)
        with patch('services.draft_first.layout_state.selected_layout', return_value=None):
            result = public_layout(Connection(job), 'sid', 1)
        self.assertEqual(job, before, 'Historical result must remain immutable')
        return result['job']

    def test_previous_safety_release_is_stale(self):
        self.assertFalse(self.project('word-inplace-v1.20261114.6')['renderer_current'])

    def test_current_release_can_be_reused(self):
        self.assertTrue(self.project(RENDERER)['renderer_current'])

    def test_missing_release_is_stale(self):
        self.assertFalse(self.project(None)['renderer_current'])


class UnsafeRegeneration(TestCase):
    def test_old_unsafe_source_cannot_save_a_new_preview(self):
        from io import BytesIO
        from hashlib import sha256
        from docx import Document
        from tests.word_inplace_fixtures import source_docx, content, spec
        from tests.test_layout_word_only import Jobs, Store, Drafts
        from services.draft_first.layout_worker import run_layout_job
        document = Document(BytesIO(source_docx()))
        document.paragraphs[5].insert_paragraph_before('请将答案1.A 2.B 3.C填涂在答题卡上')
        buffer = BytesIO()
        document.save(buffer)
        source = buffer.getvalue()
        job = {'job_id': 'regenerated', 'session_id': 'sid', 'version': 1,
               'status': 'QUEUED', 'attempts': [], 'input': {
                   'source': {'storage_key': 'original', 'sha256': sha256(source).hexdigest()},
                   'content': content(), 'spec': spec(), 'scoring': None, 'assets': {},
                   'format': 'word'}}
        jobs, store = Jobs(job), Store(source)
        with patch('services.draft_first.layout_worker.DraftRepository', Drafts), \
             patch('services.draft_first.layout_worker.TemplateFileStore', return_value=store), \
             patch('services.draft_first.layout_worker._prepare_binding', side_effect=AssertionError('model forbidden')), \
             patch('services.draft_first.layout_worker._build_preview', side_effect=AssertionError('PDF forbidden')):
            run_layout_job('regenerated', repository=jobs)
        self.assertEqual(jobs.job['status'], 'FAILED')
        self.assertEqual(store.saved, [])
        self.assertFalse((jobs.job.get('result') or {}).get('previews'))
