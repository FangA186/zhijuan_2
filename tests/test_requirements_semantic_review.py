import unittest
from unittest.mock import Mock, patch
from reference_code.adapter_contract import RunResult
from tests.requirements_fixture import fixture
from tests.test_requirements_worker import Jobs
from services.requirements.worker import run_interpretation
from services.requirements.semantic_review import assert_reviewed, validate_review


def verdict(status, issues=None):
    return RunResult('SUCCEEDED', {'status': status, 'source_ids': ['scope:0'],
        'summary': '合成复核', 'issues': issues or []}, (), {}, None)


class SemanticReviewTests(unittest.TestCase):
    def execute(self, outputs):
        jobs = Jobs(); runtime = Mock(); runtime.run.side_effect = outputs
        sessions = Mock(); sessions.current.return_value = True
        with patch('services.requirements.worker.RequirementsRepository', return_value=sessions):
            run_interpretation('j', repository=jobs, runtime=runtime)
        return jobs.job, runtime

    def test_pass_binds_full_sources_and_candidate(self):
        job, runtime = self.execute([RunResult('SUCCEEDED', fixture()[3], (), {}, None), verdict('PASS')])
        self.assertEqual(job['status'], 'COMPLETED')
        assert_reviewed(job)
        review_input = runtime.run.call_args_list[1].args[0]['active_request']['payload']
        self.assertEqual(review_input['sources'][0]['text'], '第四单元除外')
        self.assertNotIn('prior_extractions', review_input)
        job['result']['proposal']['summary'] = '修改后的候选'
        with self.assertRaises(ValueError): assert_reviewed(job)

    def test_unknown_review_never_retries_or_allows_confirmation(self):
        job, runtime = self.execute([RunResult('SUCCEEDED', fixture()[3], (), {}, None), RunResult('UNKNOWN', None, (), {}, 'unknown')])
        self.assertEqual(job['status'], 'RECONCILING')
        self.assertEqual(runtime.run.call_count, 2)
        with self.assertRaises(ValueError): assert_reviewed(job)

    def test_review_requires_teacher_and_fail_triggers_repair(self):
        issue = {'message': '原文需要明确', 'source_id': 'scope:0', 'quote': '第四单元除外'}
        job, _ = self.execute([RunResult('SUCCEEDED', fixture()[3], (), {}, None), verdict('REVIEW', [issue])])
        self.assertEqual(job['result']['questions'], ['原文需要明确'])
        with self.assertRaises(ValueError): assert_reviewed(job)
        repaired = fixture()[3]; repaired['summary'] = '修订后候选'
        wrapper = {'business_changes': False, 'requirements_proposal': repaired}
        job, _ = self.execute([RunResult('SUCCEEDED', fixture()[3], (), {}, None), verdict('FAIL', [issue]),
                               RunResult('SUCCEEDED', wrapper, (), {}, None), verdict('PASS')])
        self.assertEqual([r['role'] for r in job['attempts']],
                         ['requirements_interpreter', 'requirements_reviewer', 'planner_repair', 'requirements_reviewer'])
        assert_reviewed(job)

    def test_invented_quote_and_missing_coverage_rejected(self):
        sources = fixture()[1]
        for value in [{'status':'PASS','source_ids':[],'summary':'合成','issues':[]},
                      {'status':'FAIL','source_ids':['scope:0'],'summary':'合成',
                       'issues':[{'message':'错误','source_id':'scope:0','quote':'原文没有此内容'}]}]:
            with self.assertRaises(ValueError): validate_review(value, sources)
