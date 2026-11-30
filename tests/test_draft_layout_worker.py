"""No blind replays: model uncertainty and renderer faults keep their true state."""
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from tests.test_draft_container_binding import sample
from services.draft_first.layout_worker import run_layout_job


class Jobs:
    def __init__(self,job):self.job=job
    def get_by_job_id(self,identifier):return deepcopy(self.job)
    def replace(self,job,version):
        assert version==self.job['version']
        self.job={**deepcopy(job),'version':version+1};return deepcopy(self.job)


class Drafts:
    def __init__(self,jobs):self.jobs=jobs
    def finish_layout(self,job,status,error,result=None):
        self.jobs.replace({**job,'status':status,'error':error,'result':result},job['version'])


class Worker(TestCase):
    def run_case(self,status,render_error=False):
        raw,content,proposal=sample()
        job={'job_id':'job','session_id':'sid','version':1,'status':'QUEUED','attempts':[],
             'input':{'source':{'storage_key':'source','sha256':sha256(raw).hexdigest()},'content':content}}
        jobs=Jobs(job);calls=[]
        def run(*args):
            calls.append(args[0]['active_request']['task_ref'])
            return SimpleNamespace(status=status,payload=proposal,usage={},error_code='test-error')
        runtime=SimpleNamespace(run=run)
        with patch('services.draft_first.layout_worker.DraftRepository',Drafts), \
             patch('services.draft_first.layout_worker.TemplateFileStore',return_value=SimpleNamespace(read=lambda _:raw)), \
             patch('services.draft_first.layout_worker._build_preview',side_effect=(OSError('disk unavailable') if render_error == 'io' else ValueError('render-failed')) if render_error else None):
            run_layout_job('job',repository=jobs,runtime=runtime)
        return jobs.job,calls

    def test_unknown_never_retries_or_publishes_success(self):
        job,calls=self.run_case('UNKNOWN')
        self.assertEqual(len(calls),1);self.assertEqual(job['status'],'RECONCILING');self.assertIsNone(job['result'])

    def test_timeout_is_retained_as_unknown_not_reissued(self):
        job,calls=self.run_case('TIMED_OUT')
        self.assertEqual(len(calls),1);self.assertEqual(job['status'],'RECONCILING')

    def test_known_renderer_failure_does_not_spend_another_model_call(self):
        job,calls=self.run_case('SUCCEEDED',True)
        self.assertEqual(len(calls),1);self.assertEqual(job['status'],'FAILED')
        self.assertIn('render-failed',job['error'])

    def test_known_post_model_io_failure_is_not_unknown_and_keeps_valid_mapping(self):
        job,calls=self.run_case('SUCCEEDED','io')
        self.assertEqual(len(calls),1);self.assertEqual(job['status'],'FAILED')
        self.assertIsNotNone(job.get('compiled_candidate'))
