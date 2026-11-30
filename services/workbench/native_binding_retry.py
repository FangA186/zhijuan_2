"""Only trusted local no-call failure or settled rejected candidates permit a new attempt."""
import copy
from .plan_resume_guard import digest

# dsh records provider usage directly on assistant/message; the relay proxy is not in its path.
_TRUSTED_USAGE_SOURCES = {'budget_proxy', 'dsh_events'}

CONTEXT_FIELDS = ('workbench_session_id', 'template_id', 'source_revision', 'original_sha256',
                  'native_frozen_structure', 'native_frozen_draft', 'frozen_spec_revision', 'frozen_plan_hash')


def same_binding_context(previous, new):
    return all(previous.get(key) == new.get(key) for key in CONTEXT_FIELDS)


def select_feedback_source(previous):
    """上游抖动产生的无输出终态失败不抹掉更近一次带拒绝诊断的完整候选。"""
    with_candidate = [job for job in previous if isinstance(job.get('native_candidate'), dict)
                      and job.get('native_rejection_diagnostic')]
    if with_candidate:
        return max(with_candidate, key=lambda item: item.get('created_at', ''))
    return max(previous, key=lambda item: item.get('created_at', ''))


def retry_feedback(previous, new):
    if (previous.get('status') != 'FAILED' or not previous.get('native_bootstrap') or previous.get('stop_requested')
            or not same_binding_context(previous, new)):
        raise ValueError('旧绑定任务或冻结身份未满足显式修复条件')
    if (previous.get('error_code') == 'HERMES_NATIVE_BINDING_PREPARE_FAILED'
            and not any(previous.get(k) for k in ('hermes_run_id', 'run_ids', 'usage', 'usage_runs', 'native_candidate'))):
        return {'previous_job_id': previous['job_id'], 'kind': 'local_prepare_failure',
                'diagnostic': previous.get('native_local_diagnostic')}
    if (previous.get('native_binding_terminal') == 'FAILED'
            and previous.get('native_upstream_error_code') in {'HERMES_PROVIDER_TERMINAL_FAILED','HERMES_PROVIDER_OUTPUT_INCOMPLETE',
                                                               'HERMES_RECONCILED_TERMINAL','HERMES_RECONCILED_RUN_NOT_FOUND'}
            and not previous.get('native_candidate') and previous.get('hermes_run_id')
            and previous.get('run_ids') == [previous['hermes_run_id']] and not previous.get('usage_runs')):
        # 运行注册表证明的终态失败且收据未结算；费用仍按未知保留，不并入新回执。
        return {'previous_job_id':previous['job_id'],'previous_run_id':previous['hermes_run_id'],
                'kind':'confirmed_provider_terminal','usage_status':'unknown'}
    usage = previous.get('usage_runs') or []
    candidate = previous.get('native_candidate')
    if (previous.get('native_binding_terminal') == 'FAILED'
            and previous.get('native_upstream_error_code') == 'HERMES_RECONCILED_TERMINAL'
            and not previous.get('partial') and not candidate
            and previous.get('run_ids') == [previous.get('hermes_run_id')]
            and previous.get('hermes_run_id') and len(usage) == 1):
        row = usage[0]
        if (row.get('source') in _TRUSTED_USAGE_SOURCES
                and row.get('task_ref') == 'workbench-structure-' + previous['job_id']
                and all(type(row.get(k)) is int and row[k] >= 0 for k in
                        ('prompt_tokens', 'completion_tokens', 'total_tokens'))
                and row['prompt_tokens'] + row['completion_tokens'] == row['total_tokens']):
            return {'previous_job_id': previous['job_id'], 'previous_run_id': previous['hermes_run_id'],
                    'kind': 'confirmed_terminal_with_settled_usage'}
    if (previous.get('native_binding_terminal') != 'SUCCEEDED'
            or previous.get('error_code') != 'HERMES_NATIVE_BINDING_REJECTED'
            or not isinstance(candidate, dict) or previous.get('native_candidate_sha256') != digest(candidate)
            or not previous.get('native_rejection_diagnostic') or previous.get('partial')
            or previous.get('run_ids') != [previous.get('hermes_run_id')]
            or not previous.get('hermes_run_id') or len(usage) != 1):
        raise ValueError('旧运行或预算尚未确认；不能再次调用')
    row = usage[0]
    fields = ('prompt_tokens', 'completion_tokens', 'total_tokens')
    if (row.get('source') not in _TRUSTED_USAGE_SOURCES
            or row.get('task_ref') != 'workbench-structure-' + previous['job_id']
            or any(type(row.get(k)) is not int or row[k] < 0 for k in fields)
            or row['prompt_tokens'] + row['completion_tokens'] != row['total_tokens']):
        raise ValueError('旧候选缺少完整受信预算回执')
    return {'previous_job_id': previous['job_id'], 'kind': 'trusted_rejected_candidate',
        'previous_run_id': previous['hermes_run_id'], 'candidate': copy.deepcopy(candidate),
        'candidate_sha256': digest(candidate), 'diagnostic': previous['native_rejection_diagnostic']}
