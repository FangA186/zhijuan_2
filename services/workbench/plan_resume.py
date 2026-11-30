"""Explicit teacher continuation; does not invoke advance, update_spec or PlanningService."""
import copy
from uuid import uuid4
from datetime import datetime, timezone
from services.api.repositories import PostgresJobRepository
from services.exam.job_service import GenerationJobService
from services.exam.template_generation import verify_current_template
from .repository import WorkbenchRepository
from .plan_resume_guard import digest, freeze_layout, validate_plan


def resume_generation_from_plan(session_id, version, key, plan_job_id, plan_hash, layout_mode,
                                authorize_generation, *, repository=None):
    if authorize_generation is not True:
        raise ValueError('必须明确授权从已有蓝图继续生成')
    repo = repository or PostgresJobRepository()
    session = WorkbenchRepository(repo).get(session_id)
    if not session or session['exam_id'] in (None, 'current'):
        raise ValueError('独立工作会话不存在')
    with repo.psycopg.connect(repo.dsn) as conn:
        draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s',
                             (session['exam_id'],)).fetchone()
        planning = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s',
                                ('planning:' + session['exam_id'],)).fetchone()
        source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
            'WHERE template_id=%s', ((session['state'].get('structure') or {}).get('template_id'),)).fetchone()
        existing = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s',
                               (session['exam_id'],)).fetchone()
    if not draft or not planning or not source or not source[1]:
        raise ValueError('规划或受信原件未就绪')
    spec, plan = validate_plan(session, draft[0], planning[0], plan_job_id, plan_hash)
    native_overlay = None
    try:
        verify_current_template(spec, plan.get('template_snapshot'), exam_id=session['exam_id'])
    except ValueError:
        if layout_mode != 'native': raise
        from .plan_native_overlay import make_native_overlay
        native_overlay = make_native_overlay(session, spec, plan, source[1])
    if layout_mode == 'native' and spec.get('generation_mode') != 'student_only':
        raise ValueError('原生排版仅允许冻结的学生卷模式')
    layout = freeze_layout(session, source[1], layout_mode)
    request_hash = digest([session_id, version, plan_job_id, plan_hash, layout_mode, True])
    if not existing and not GenerationJobService.runtime_readiness().get('ready'):
        raise ValueError('出题服务尚未就绪；没有重新规划')
    now = datetime.now(timezone.utc).isoformat()
    job = {'job_id': str(uuid4()), 'exam_id': session['exam_id'], 'revision': plan['revision'],
        'spec_revision': draft[0]['spec_revision'], 'status': 'QUEUED', 'version': 1,
        'total_slots': len(plan['slots']), 'completed_slots': 0, 'tokens_used': None,
        'estimated_cost_cny': None, 'usage_status': 'UNKNOWN', 'started_at': None, 'updated_at': now,
        'slots': [{**copy.deepcopy(slot), 'status': 'PENDING'} for slot in plan['slots']], 'logs': [],
        'generation_mode': spec.get('generation_mode', 'full'), 'spec_snapshot': copy.deepcopy(spec),
        'plan_snapshot': copy.deepcopy(plan), 'reference_layout_snapshot': layout,
        'workbench_session_id': session_id,
        'plan_resume_authorization': {'request_key': key, 'request_hash': request_hash,
            'plan_job_id': plan_job_id, 'layout_mode': layout_mode, 'layout_sha256': digest(layout),
            'authorize_generation': True, 'session_version': version, 'created_at': now}}
    if native_overlay is not None: job['native_layout_overlay'] = native_overlay
    from .plan_resume_repository import admit_plan_resume
    return admit_plan_resume(repo, session, version, draft[0], planning[0], source, job)
