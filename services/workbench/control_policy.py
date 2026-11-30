"""Current-session control targets and conservative interruption policy."""
import copy

ACTIVE = {'QUEUED', 'RUNNING', 'RECONCILING', 'PAUSED'}
TERMINAL = {'COMPLETED', 'FAILED', 'CANCELLED', 'PARTIAL_FAILED'}


def target_ids(state):
    workflow, layout = state.get('workflow') or {}, state.get('reference_layout') or {}
    return list(dict.fromkeys(x for x in [(state.get('task') or {}).get('id'),
        workflow.get('plan_id'), workflow.get('generation_job_id'), layout.get('job_id'),
        (layout.get('adaptation') or {}).get('job_id')] if x))


def owns(job, session_id, exam_id):
    return (job.get('workbench_session_id') == session_id or job.get('session_id') == session_id
            or job.get('target_exam_id') == exam_id and job.get('job_kind') == 'planning')


def interrupt_reason(job):
    if job.get('status') == 'RECONCILING': return '运行结果待核对；保留原运行，不重复中断或重发。'
    if job.get('status') == 'QUEUED': return ''
    if job.get('native_bootstrap') or job.get('semantic_rebind'):
        return '当前原版式绑定阶段暂不支持中断，请等待终态或只读对账。'
    if job.get('job_kind') in {'reference_layout', 'reference_layout_adaptation'}:
        return '当前版式处理阶段暂不支持中断，请等待结束。'
    if job.get('stage') in {'executing', 'applying'}: return '正在原子应用结果，请稍候再读取状态。'
    return ''


def controls(data, jobs):
    active = [j for j in jobs if j.get('status') in ACTIVE]
    pending = any(j.get('control_interrupt') and j.get('status') == 'RECONCILING' for j in active)
    reason = next((interrupt_reason(j) for j in active if interrupt_reason(j)), '')
    rendering = (data['state'].get('workflow') or {}).get('stage') == 'rendering'
    workflow_active = (data['state'].get('workflow') or {}).get('stage') in {'planning', 'generating', 'reconciling', 'rendering'}
    editable = not active and not workflow_active and data['exam_id'] != 'current'
    from services.material_understanding.interruption import can_return_to_materials
    from .reconciling_unlock import can_archive_reconciling
    return {'can_return_to_materials': can_return_to_materials(data['state'], active),
        'can_archive_reconciling': can_archive_reconciling(data['state'], active),
        'can_interrupt': bool(active or rendering) and not reason,
        'interrupt_reason': reason or ('没有可中断的活动任务。' if not active and not rendering else ''),
        'pending': pending, 'can_edit': editable,
        'edit_reason': '' if editable else '兼容会话暂不支持此编辑入口，请使用独立试卷会话。' if data['exam_id'] == 'current'
            else reason if reason else '请先中断并等待任务终态确认后编辑。',
        'revision': copy.deepcopy(data['state'].get('input_revision')),
        'interruption': copy.deepcopy(data['state'].get('interruption'))}


def revised_messages(data):
    changes = data['state'].get('message_text_revisions') or {}
    return [dict(m, original_text=m.get('text', ''), text=changes[m['id']], edited=True)
        if m.get('id') in changes else m for m in data['messages']]
