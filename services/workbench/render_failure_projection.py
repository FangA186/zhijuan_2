"""A failed local render cannot leave a completed generation displayed as running."""
import re


def render_failure_task(repository, workflow, error):
    job_id = workflow.get('generation_job_id')
    if not job_id:
        return None
    try:
        job = repository.jobs.get_by_job_id(job_id)
    except Exception:
        return None  # Unavailable execution evidence must never invent a terminal state.
    if not isinstance(job,dict) or job.get('status') != 'COMPLETED':
        return None
    code = str(error)
    if not re.fullmatch(r'NATIVE_[A-Z0-9_]{1,150}',code):
        code = 'FILE_RENDER_FAILED'
    return {'id':job_id,'status':'FAILED','stage':'rendering','error_code':code,
        'error':'题目已保存，原版式文件生成失败；修复后只重建文件。',
        'completed_slots':job.get('completed_slots'),'total_slots':job.get('total_slots')}
