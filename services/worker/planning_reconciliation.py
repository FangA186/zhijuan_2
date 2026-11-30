"""Explicit GET-only confirmation of a stopped planner; never replay an unknown run."""
from services.api.planning_repository import PlanningRepository
from services.api.store import store, store_for_exam
from services.exam.question_service import QuestionService
from services.exam.job_contracts import _now


def reconcile_planning_cancelled(job_id, *, repository=None, adapter=None):
    """Close only a verified empty native cancellation, without attributing provider cost."""
    repo = repository or PlanningRepository()
    job = repo.get_by_job_id(job_id)
    if not job or job.get('job_kind') != 'planning' or job.get('status') != 'RECONCILING':
        raise ValueError('仅可核对待对账的规划任务')
    run_id = job.get('run_id')
    if not isinstance(run_id, str) or not run_id.startswith('run_') or job.get('result'):
        raise ValueError('规划调用标识缺失或已有结果，不可作为空取消处理')
    agent = adapter or QuestionService.get_adapter()
    native = agent.get_terminal(run_id)
    if native is None:
        raise ValueError('Hermes 状态不可核对，保留待对账')
    if (native.get('run_id') != run_id or native.get('status') != 'cancelled'
            or native.get('completed') is not False or native.get('partial') is not False
            or native.get('output') not in (None, '')):
        raise ValueError('未确认同一调用已取消且无可应用输出，保留待对账')
    exam_id = job.get('target_exam_id', 'current')
    state = store if exam_id == 'current' else store_for_exam(exam_id)
    if (state.get_spec_revision() != job['spec_revision']
            or state.get_canonical_spec() != job['spec_snapshot']
            or state.get_blueprint().get('plan_hash') != job.get('base_plan_hash')):
        raise ValueError('配置或蓝图已变化，保留待对账')
    previous_error = job.get('error')
    job.update(status='CANCELLED', error='HERMES_CANCELLED_CONFIRMED_NO_PLAN',
        native_reconciled_status='cancelled', native_reconciled_at=_now(),
        cost_reconciliation='unattributed')
    # Preserve original run_id, usage and error history; admission archives the old job on a new explicit request.
    job['reconciled_from_error'] = previous_error
    return repo.replace(job, job['version'])
