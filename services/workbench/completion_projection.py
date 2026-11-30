"""Content-free preparation progress, bound to the actual completion job and session."""
import re
from .structure_feedback import _safe_time


def project_completion_task(job, session, task_id):
    if (job.get('job_id') != task_id or job.get('job_kind') != 'workbench_message'
            or not isinstance(job.get('template_completion'), dict)
            or job.get('session_id') != session.get('session_id')
            or job.get('exam_id') not in {session.get('exam_id'), 'workbench:' + task_id}):
        return None
    status = job.get('status')
    if status not in {'QUEUED', 'RUNNING', 'RECONCILING', 'FAILED', 'COMPLETED', 'CANCELLED'}:
        status = 'RECONCILING'
    message = {'QUEUED': '等待后台补齐题型与分值；尚未开始命题。',
        'RUNNING': '正在补齐缺失题型与分值；尚未开始命题。',
        'RECONCILING': '补齐结果尚未确认，正在核对原任务；不会自动重发。',
        'FAILED': '题型与分值补齐未完成；尚未开始命题。',
        'COMPLETED': '补齐阶段已结束，请查看后续任务状态。',
        'CANCELLED': '补齐任务已取消；尚未开始命题。'}[status]
    if status == 'COMPLETED' and job.get('followup_error_code') == 'SPECIFICATION_VALIDATION_FAILED':
        message = '题型与分值已补齐并保存；后续规格仍需核对，未重新解析或命题。'
    stage = {'QUEUED': 'queued', 'RUNNING': 'planning', 'RECONCILING': 'reconciling',
             'FAILED': 'failed', 'COMPLETED': 'done', 'CANCELLED': 'failed'}[status]
    mid = job.get('message_id')
    run_id = job.get('hermes_run_id')
    return {'id': task_id, 'kind': 'template_completion', 'status': status, 'stage': stage,
        'message_id': mid if isinstance(mid, str) and re.fullmatch(r'[A-Za-z0-9_:-]{1,200}', mid) else None,
        **{key: _safe_time(job.get(key)) for key in ('created_at', 'started_at', 'updated_at', 'deadline_utc')},
        'version': job.get('version'), 'progress': None,
        'run_id': run_id if isinstance(run_id, str) and re.fullmatch(r'run_[A-Za-z0-9_-]{8,96}', run_id) else None,
        'error': message if status in {'FAILED', 'CANCELLED', 'RECONCILING'} else None,
        'feedback': {'message': message, **{key: _safe_time(job.get(key)) for key in ('started_at', 'updated_at')}}}


def completion_workflow(workflow, task):
    if workflow and task and task.get('kind') == 'template_completion':
        return {**workflow, 'summary': task['feedback']['message']}
    return workflow
