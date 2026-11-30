"""Batch 1 tests for Word/PDF decoupling in layout_worker and layout_preview."""
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from services.draft_first.canonical_student_word import DOCX_MEDIA, compile_student_word
from services.draft_first.layout_adoption_guard import preview_ready_for_teacher
from services.draft_first.layout_pdf_fallback import PdfConversionError, convert_and_check_pdf
from services.draft_first.layout_worker import run_layout_job
from tests.test_draft_container_binding import sample


class _Jobs:
    def __init__(self, job):
        self.job = job

    def get_by_job_id(self, identifier):
        return deepcopy(self.job)

    def replace(self, job, version):
        assert version == self.job['version']
        self.job = {**deepcopy(job), 'version': version + 1}
        return deepcopy(self.job)


class _Drafts:
    def __init__(self, jobs):
        self.jobs = jobs

    def finish_layout(self, job, status, error, result=None):
        self.jobs.replace({**job, 'status': status, 'error': error, 'result': result}, job['version'])


class WordPdfDecouplingTests(TestCase):
    def test_pdf_failure_retains_word_preview_while_blocking_word_pdf_confirm(self):
        raw, content, _ = sample()
        docx_bytes = b'PK\x03\x04valid-word-preview'
        compiled = compile_student_word(sha256(raw).hexdigest(), content, {'title': '测试卷'}, None)
        word_asset = {'media_type': DOCX_MEDIA, 'storage_key': 'k-word', 'sha256': sha256(docx_bytes).hexdigest()}
        store = SimpleNamespace(read=lambda _: raw, save=lambda d, name, b: word_asset)
        job = {
            'job_id': 'job-1', 'session_id': 'sid-1', 'job_kind': 'draft_layout',
            'version': 1, 'status': 'QUEUED', 'attempts': [],
            'input': {
                'source': {'storage_key': 'source', 'sha256': sha256(raw).hexdigest()},
                'content': content,
                'spec': {'title': '测试卷', 'content_outline': {'reference_content_mode': 'questions'}},
                'assets': {}, 'canonical_student_word': True, 'format': 'word_pdf',
            },
        }
        jobs = _Jobs(job)
        with patch('services.draft_first.layout_worker.DraftRepository', _Drafts), \
             patch('services.draft_first.layout_worker.TemplateFileStore', return_value=store), \
             patch('services.draft_first.canonical_student_word.render_student_word', return_value=docx_bytes), \
             patch('services.draft_first.template_quality.source_reference_pdf', return_value=b'%PDF-1.4\n%%EOF'), \
             patch('services.draft_first.docx_helpers.pdf_from_docx', side_effect=OSError('soffice timeout')):
            run_layout_job('job-1', repository=jobs, runtime=SimpleNamespace())

        settled = jobs.job
        self.assertEqual(settled['status'], 'FAILED')
        self.assertIn('Word 预览已生成，PDF 转换失败', settled['error'])
        result = settled['result']
        self.assertTrue(result['word_ready'])
        self.assertFalse(result['pdf_ready'])
        self.assertEqual([a['media_type'] for a in result['previews']], [DOCX_MEDIA])
        self.assertFalse(preview_ready_for_teacher(settled))

    def test_convert_and_check_pdf_raises_partial_result_on_value_error(self):
        raw, content, _ = sample()
        word_asset = {'media_type': DOCX_MEDIA, 'storage_key': 'k-w', 'sha256': 'a' * 64}
        with patch('services.draft_first.template_quality.source_reference_pdf', return_value=b'%PDF-1.4'), \
             patch('services.draft_first.docx_helpers.pdf_from_docx', side_effect=ValueError('PDF转换结果不完整')):
            with self.assertRaises(PdfConversionError) as ctx:
                convert_and_check_pdf(
                    raw, b'word', word_asset, content,
                    {'spec': {'content_outline': {'reference_content_mode': 'questions'}}},
                    {'strategy': 'canonical_student_word_v1'},
                    SimpleNamespace(), [], canonical=True, scoring=None,
                )
        self.assertEqual(ctx.exception.partial_result['previews'], [word_asset])
        self.assertFalse(ctx.exception.partial_result['pdf_ready'])
