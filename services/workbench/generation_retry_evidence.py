"""GET-only terminal authority for a teacher's explicit failed-student-slot retry."""
from datetime import datetime, timezone
import re
from services.api.job_attempts import generation_ref, run_record_key
from services.exam.generation_mode import validate_job_mode


def failed_slots(job):
    if (validate_job_mode(job) != 'student_only' or job.get('status') != 'PARTIAL_FAILED'
            or not job.get('workbench_session_id') or (job.get('reference_layout_snapshot') or {}).get('mode') not in {'native','pdf_components'}):
        raise ValueError('仅已终结的学生卷部分失败任务可显式重试失败题')
    slots = job.get('slots') or []
    if not slots or any(slot.get('status') not in {'READY', 'REVIEW_REQUIRED', 'FAIL'} for slot in slots):
        raise ValueError('任务还有活动或结果未知的题目，不能新建调用')
    failed = [slot for slot in slots if slot.get('status') == 'FAIL']
    if not failed:
        raise ValueError('没有可重试的失败题')
    return failed


def failure_evidence(job, results, transport, *, expected_model=None):
    from services.api.settings import settings
    expected_model = expected_model or settings.deepseek_model_id
    proofs = []
    for slot in failed_slots(job):
        key = run_record_key(slot, 'author', slot.get('repair_attempt', 0))
        record = job.get('run_refs', {}).get(slot['slot_id'], {}).get(key) or {}
        ref = generation_ref(job['job_id'], slot) + ':author'
        if slot.get('repair_attempt', 0):
            ref += ':repair:' + str(slot['repair_attempt'])
        prior_result = results.get(slot['slot_id'])
        failure = slot.get('failure') or {}
        run_id = record.get('run_id')
        if (record.get('task_ref') != ref or not isinstance(run_id, str)
                or re.fullmatch(r'run_[A-Za-z0-9_-]{8,96}', run_id) is None):
            # 上游在“受理”阶段就失败（如 502）时不会产生 run_id，也没有任何作答结果；
            # 这种未受理的失败可以安全重发，不能因为缺少运行号把整卷永久锁死。
            local_codes={'DSH_ADMISSION_EVENT_REJECTED_BEFORE_PROMPT','STUDENT_LISTENING_SOURCE_UNSUPPORTED','LOCAL_SLOT_NOT_DISPATCHED'}
            if not prior_result and failure.get('phase') == 'author' and failure.get('code') in local_codes and not run_id:
                proofs.append({'slot_id': slot['slot_id'], 'kind': 'unadmitted_authoring_failure',
                               'failure_code': failure.get('code')})
                continue
            raise ValueError('失败题缺少受信原调用绑定，不能重新发送')
        response = transport._request('GET', '/v1/runs/' + run_id, timeout=2.0)
        if response.status_code != 200:
            raise ValueError('失败题原生状态尚不可确认')
        state = response.json()
        if (not isinstance(state, dict) or state.get('run_id') != run_id
                or state.get('model') != expected_model or state.get('partial') is not False
                or state.get('interrupted') is not False):
            raise ValueError('失败题原生角色模型或完整性不匹配')
        if failure.get('code') == 'HERMES_FAILED' and failure.get('phase') == 'author':
            if (state.get('status') != 'failed' or state.get('completed') is not False or prior_result
                    or any(state.get(name) for name in ('output', 'result', 'payload', 'messages', 'final', 'final_response'))):
                raise ValueError('旧作者调用必须明确失败且无输出；未知调用不能重新发送')
            kind = 'native_failed_without_output'
        else:
            raise ValueError('已有失败候选或非作者失败需版本化修订；本入口仅恢复无候选作者失败')
        proofs.append({'slot_id': slot['slot_id'], 'phase': 'author', 'task_ref': ref, 'run_id': run_id,
            'source': 'hermes_native_get', 'path': '/v1/runs/' + run_id, 'model': state['model'],
            'native_status': state['status'], 'partial': False, 'kind': kind,
            'checked_at': datetime.now(timezone.utc).isoformat(), 'cost_known': False})
    return proofs


def run_audit(job, slots):
    audit = []
    for slot in slots:
        for phase, record in job.get('run_refs', {}).get(slot['slot_id'], {}).items():
            usage = record.get('usage') or {}
            audit.append({'slot_id': slot['slot_id'], 'phase': phase,
                'task_ref': record.get('task_ref'), 'run_id': record.get('run_id'),
                'partial': record.get('partial'), 'resume_attempt': slot.get('resume_attempt', 0),
                'usage': {key: value for key, value in usage.items()
                          if key in {'input_tokens', 'output_tokens', 'total_tokens', 'cache_read_tokens', 'cache_write_tokens'}
                          and type(value) is int and value >= 0},
                'usage_known': (all(type(usage.get(k)) is int and usage[k] >= 0
                    for k in ('input_tokens', 'output_tokens', 'total_tokens'))
                    and usage['total_tokens'] == usage['input_tokens'] + usage['output_tokens']), 'cost_known': False,
                'failure_code': (slot.get('failure') or {}).get('code')})
    return audit


def assert_safe_paused_resume(job):
    if job.get('status') != 'PAUSED':
        raise ValueError('学生工作会话须使用显式失败题恢复；未决调用不能重新发送')
    for slot in job.get('slots', []):
        if slot.get('status') in {'READY', 'REVIEW_REQUIRED'}:
            continue
        if (slot.get('status') != 'PENDING' or slot.get('failure')
                or job.get('run_refs', {}).get(slot['slot_id'])):
            raise ValueError('暂停题目含失败或未知调用，不能通过通用恢复重新发送')
