"""Word-only layout job: no PDF conversion, no model call, honest REVIEW status."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from tests.word_inplace_fixtures import content, source_docx, spec
from services.draft_first.layout_worker import run_layout_job


class Jobs:
    def __init__(self, job):
        self.job = job

    def get_by_job_id(self, identifier):
        return deepcopy(self.job)

    def replace(self, job, version):
        assert version == self.job['version']
        self.job = {**deepcopy(job), 'version': version + 1}
        return deepcopy(self.job)


class Drafts:
    def __init__(self, jobs):
        self.jobs = jobs

    def current_spec(self, sid):
        return self.jobs.job['input']['spec']

    def finish_layout(self, job, status, error, result=None):
        self.jobs.replace({**job, 'status': status, 'error': error, 'result': result}, job['version'])


class Store:
    def __init__(self, source):
        self.source = source
        self.saved = []

    def read(self, key):
        return self.source

    def save(self, template_id, filename, data, media_type=None, asset_id=None):
        asset = {'storage_key': template_id + '/' + filename, 'sha256': sha256(data).hexdigest(),
                 'media_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                 'size': len(data)}
        self.saved.append(asset)
        return asset


class WordOnly(TestCase):
    def run_case(self, content_data=None, fmt='word'):
        source = source_docx()
        job = {'job_id': 'job', 'session_id': 'sid', 'version': 1, 'status': 'QUEUED',
               'attempts': [],
               'input': {'source': {'storage_key': 'source', 'sha256': sha256(source).hexdigest()},
                         'content': content_data or content(), 'spec': spec(), 'scoring': None,
                         'assets': {}, 'format': fmt}}
        jobs = Jobs(job)
        store = Store(source)
        forbidden = AssertionError('Word-only不能转换PDF或调用模型')
        with patch('services.draft_first.layout_worker.DraftRepository', Drafts), \
             patch('services.draft_first.layout_worker.TemplateFileStore', return_value=store), \
             patch('services.draft_first.docx_helpers.pdf_from_docx', side_effect=forbidden), \
             patch('services.draft_first.template_quality.source_reference_pdf', side_effect=forbidden), \
             patch('services.draft_first.layout_worker._prepare_binding', side_effect=forbidden), \
             patch('services.draft_first.layout_worker._build_preview', side_effect=forbidden), \
             patch('services.draft_first.layout_worker.reviewed_layout', side_effect=forbidden):
            run_layout_job('job', repository=jobs, runtime=None)
        return jobs.job, store

    def test_word_only_completes_without_pdf_or_model(self):
        job, store = self.run_case()
        self.assertEqual(job['status'], 'COMPLETED')
        self.assertEqual(len(store.saved), 1)
        result = job['result']
        self.assertEqual([asset['media_type'] for asset in result['previews']],
                         ['application/vnd.openxmlformats-officedocument.wordprocessingml.document'])
        self.assertEqual(result['quality']['status'], 'REVIEW')
        self.assertTrue(result['quality']['word_only'])
        self.assertEqual(result['quality']['checks_id'], 'word_only')
        self.assertEqual(result['visual_review']['status'], 'REVIEW')
        self.assertFalse(result['visual_review']['can_continue'])
        self.assertEqual(result['compiled']['strategy'], 'word_inplace_v1')
        self.assertEqual(result['candidate_sha256'], store.saved[0]['sha256'])

    def test_unsupported_structure_fails_without_fallback(self):
        broken = deepcopy(content())
        broken['nodes'].append({'node_id': 'q_extra', 'kind': 'question',
                                'parent_id': 'sec_s1', 'order': 3,
                                'number_label': '3', 'text': '多余题目'})
        job, store = self.run_case(broken)
        self.assertEqual(job['status'], 'FAILED')
        self.assertIn('不支持原位替换', job['error'])
        self.assertEqual(store.saved, [])


class StaleHeader(TestCase):
    def test_header_change_between_admit_and_finish_blocks_the_word(self):
        source = source_docx()
        job = {'job_id': 'job', 'session_id': 'sid', 'version': 1, 'status': 'QUEUED',
               'attempts': [], 'input': {
                   'source': {'storage_key': 'source', 'sha256': sha256(source).hexdigest()},
                   'content': content(), 'spec': {**spec(), 'paper_header': {'revision': 1}},
                   'scoring': None, 'assets': {}, 'format': 'word'}}
        jobs, store = Jobs(job), Store(source)

        class Changed(Drafts):
            def current_spec(self, sid):
                return {**spec(), 'paper_header': {'revision': 2}}

        with patch('services.draft_first.layout_worker.DraftRepository', Changed), \
             patch('services.draft_first.layout_worker.TemplateFileStore', return_value=store):
            run_layout_job('job', repository=jobs, runtime=None)
        self.assertEqual(jobs.job['status'], 'FAILED')
        self.assertIn('署名设置已变化', jobs.job['error'])
        self.assertEqual(store.saved, [])


class Requests(TestCase):
    def test_layout_request_defaults_to_word_and_pdf(self):
        from services.api.routes.workbench_draft_layout_routes import LayoutRequest, RebuildRequest
        self.assertEqual(LayoutRequest(target_version=1, authorize_model=False).output_format, 'word_pdf')
        self.assertEqual(LayoutRequest(target_version=1, authorize_model=False,
                                       output_format='word').output_format, 'word')
        self.assertEqual(RebuildRequest(target_version=1).output_format, None)
        self.assertEqual(RebuildRequest(target_version=1, output_format='word').output_format, 'word')
