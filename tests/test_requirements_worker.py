import copy
import unittest
from unittest.mock import Mock, patch
from reference_code.adapter_contract import RunResult
from services.requirements.worker import run_interpretation
from tests.requirements_fixture import fixture


class Jobs:
    def __init__(self):
        nodes, sources, structure, _ = fixture()
        self.job = {'job_id':'j','exam_id':'requirements:j','session_id':'s','target_exam_id':'s',
                    'version':1,'status':'QUEUED','chunks':[],'attempts':[],'usage':{},
                    'input':{'input_hash':'synthetic-hash','sources':sources,'catalogue':nodes,'structure':structure,'values':{'total_score_x100':200}}}
    def get_by_job_id(self, identity): return copy.deepcopy(self.job)
    def replace(self, value, version, **kwargs):
        if version != self.job['version']: raise RuntimeError('version')
        self.job=copy.deepcopy({**value,'version':version+1})
        return copy.deepcopy(self.job)


class RequirementsWorkerTests(unittest.TestCase):
    def run_worker(self, results):
        jobs=Jobs(); runtime=Mock()
        pending=iter(results)
        def respond(job, *args):
            if job['active_request']['role'] == 'requirements_reviewer':
                return RunResult('SUCCEEDED', {'status':'PASS','summary':'合成复核','source_ids':[s['id'] for s in job['active_request']['payload']['sources']], 'issues':[]}, (), {}, None)
            return next(pending)
        runtime.run.side_effect=respond
        sessions=Mock();sessions.current.return_value=True
        with patch('services.requirements.worker.RequirementsRepository',return_value=sessions):
            run_interpretation('j',repository=jobs,runtime=runtime)
        return jobs.job,runtime,sessions

    def test_success_is_only_a_proposal_no_generation(self):
        p=fixture()[3]
        job,runtime,sessions=self.run_worker([RunResult('SUCCEEDED',p,(),{},None)])
        self.assertEqual(job['status'],'COMPLETED')
        self.assertEqual(job['result']['scope']['excluded_topics'],['课文4'])
        self.assertEqual(runtime.run.call_count,2)
        self.assertNotIn('scope_confirmed',job['result']['scope'])

    def test_invalid_output_can_be_repaired_but_still_needs_teacher_confirmation(self):
        p=fixture()[3]
        result={'summary':'修复覆盖字段','business_changes':False,'questions':[], 'requirements_proposal':p,'blueprint':None}
        job,runtime,_=self.run_worker([RunResult('FAILED',{},(),{},'HERMES_OUTPUT_INVALID:format'),RunResult('SUCCEEDED',result,(),{},None)])
        self.assertEqual(job['status'],'COMPLETED')
        self.assertEqual([x['role'] for x in job['attempts']],['requirements_interpreter','planner_repair','requirements_reviewer'])
        self.assertEqual(runtime.run.call_count,3)

    def test_unknown_never_retries(self):
        job,runtime,_=self.run_worker([RunResult('UNKNOWN',None,(),{},'UNKNOWN')])
        self.assertEqual(job['status'],'RECONCILING');self.assertEqual(runtime.run.call_count,1)

    def test_identical_invalid_candidate_stops(self):
        bad=RunResult('FAILED',{},(),{},'HERMES_OUTPUT_INVALID:format')
        job,runtime,_=self.run_worker([bad,bad])
        self.assertEqual(job['status'],'PAUSED');self.assertEqual(runtime.run.call_count,2)

    def test_business_changes_are_not_silently_applied(self):
        result={'summary':'需要修改','business_changes':True,'questions':['是否调整分值'], 'requirements_proposal':None,'blueprint':None}
        job,_,_=self.run_worker([RunResult('FAILED',{},(),{},'HERMES_OUTPUT_INVALID:x'),RunResult('SUCCEEDED',result,(),{},None)])
        self.assertEqual(job['result']['questions'],['是否调整分值'])
        self.assertNotIn('structure',job['result'])
