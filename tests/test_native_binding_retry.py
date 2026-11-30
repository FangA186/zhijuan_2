"""Never retry an unknown/partial or cost-uncertain bootstrap response."""
import unittest
from services.workbench.native_binding_retry import retry_feedback
from services.workbench.plan_resume_guard import digest
from tests.native_binding_fixtures import fixture


class NativeBindingRetryTests(unittest.TestCase):
    def test_confirmed_terminal_requires_exact_settled_receipt_and_no_user_cancel(self):
        old, _, _, _ = fixture('FAILED')
        old.update(native_binding_terminal='FAILED', native_upstream_error_code='HERMES_RECONCILED_TERMINAL',
            hermes_run_id='run_old', run_ids=['run_old'], usage_runs=[{'source':'budget_proxy',
            'task_ref':'workbench-structure-binding','prompt_tokens':3,'completion_tokens':2,'total_tokens':5}])
        new = {**old, 'job_id':'new'}
        self.assertEqual(retry_feedback(old, new)['kind'], 'confirmed_terminal_with_settled_usage')
        for changes in [{'status':'RECONCILING'}, {'stop_requested':True}, {'partial':True},
                        {'native_upstream_error_code':'HERMES_STATUS_UNKNOWN'}]:
            with self.assertRaises(ValueError):retry_feedback({**old, **changes}, new)

    def test_confirmed_terminal_without_settled_receipt_allows_explicit_unknown_cost_retry(self):
        # BUG-20261024-007：运行注册表终态失败且收据未结算时，允许显式重试；费用按未知保留。
        old, _, _, _ = fixture('FAILED')
        old.update(native_binding_terminal='FAILED', native_upstream_error_code='HERMES_RECONCILED_TERMINAL',
            hermes_run_id='run_old', run_ids=['run_old'], usage_runs=[])
        new = {**old, 'job_id':'new'}
        feedback = retry_feedback(old, new)
        self.assertEqual(feedback['kind'], 'confirmed_provider_terminal')
        self.assertEqual(feedback['usage_status'], 'unknown')
        with self.assertRaises(ValueError):retry_feedback({**old, 'usage_runs':[{'source':'budget_proxy',
            'task_ref':'workbench-structure-other','prompt_tokens':3,'completion_tokens':2,'total_tokens':5}]}, new)

    def test_local_prepare_failure_with_no_run_can_retry(self):
        previous, _, _, _ = fixture('FAILED')
        previous.update(error_code='HERMES_NATIVE_BINDING_PREPARE_FAILED')
        new = {**previous, 'job_id': 'new'}
        self.assertEqual(retry_feedback(previous, new)['kind'], 'local_prepare_failure')

    def test_only_settled_successful_response_rejected_by_compiler_supplies_candidate(self):
        old, _, _, _ = fixture('FAILED')
        candidate = {'bindings': []}
        old.update(error_code='HERMES_NATIVE_BINDING_REJECTED', native_binding_terminal='SUCCEEDED',
            hermes_run_id='run_old', run_ids=['run_old'], native_candidate=candidate,
            native_candidate_sha256=digest(candidate), native_rejection_diagnostic='missing mapping',
            usage_runs=[{'source': 'budget_proxy', 'task_ref': 'workbench-structure-binding',
                         'prompt_tokens': 3, 'completion_tokens': 2, 'total_tokens': 5}])
        new = {**old, 'job_id': 'new'}
        feedback = retry_feedback(old, new)
        self.assertEqual(feedback['candidate'], candidate)
        for patch in [{'status': 'RECONCILING'}, {'usage_runs': []}, {'partial': True},
                      {'native_candidate_sha256': 'changed'}, {'run_ids': ['other']}]:
            with self.assertRaises(ValueError): retry_feedback({**old, **patch}, new)
        with self.assertRaises(ValueError):
            retry_feedback(old, {**new, 'frozen_plan_hash': 'changed'})
