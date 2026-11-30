"""Content-free eligibility for explicit bootstrap and completed-plan continuation."""
import hashlib
from .plan_resume_guard import digest, validate_plan, freeze_layout
from .structure_feedback import _safe_time


def binding_actions(session, task_job, repo):
    state = session['state']
    workflow = state.get('workflow') or {}
    structure = state.get('structure') or {}
    binding = {'eligible': False, 'can_retry': False, 'reason': '当前没有待绑定的原版式。'}
    resume = {'eligible': False, 'reason': '原版式与已完成蓝图尚未同时就绪。'}
    if task_job and task_job.get('native_bootstrap'):
        binding.update(job_id=task_job['job_id'], status=task_job.get('status'), stage=task_job.get('stage'),
                       error_code=task_job.get('error_code'), started_at=_safe_time(task_job.get('started_at')),
                       updated_at=_safe_time(task_job.get('updated_at')))
    if not structure.get('template_id') or session['exam_id'] == 'current':
        return {'native_binding': binding, 'plan_resume': resume}
    if workflow.get('stage') in {'planning', 'generating', 'rendering', 'reconciling'}:
        binding['reason'] = resume['reason'] = '当前任务执行中或结果待核对；不会重新提交。'
        return {'native_binding': binding, 'plan_resume': resume}
    try:
        with repo.psycopg.connect(repo.dsn) as conn:
            source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
                'WHERE template_id=%s', (structure['template_id'],)).fetchone()
            draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s',
                                 (session['exam_id'],)).fetchone()
            planning = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s',
                                    ('planning:' + session['exam_id'],)).fetchone()
            history = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'template_id'=%s",
                                   (structure['template_id'],)).fetchall()
        if not source or not source[1] or not source[1].get('complete') or source[1].get('errors'):
            raise ValueError('原件预处理尚未就绪')
        if (task_job and task_job.get('status') not in {'COMPLETED', 'FAILED', 'CANCELLED', 'PARTIAL_FAILED'}
                or any(r[0].get('status') not in {'COMPLETED', 'FAILED', 'CANCELLED'} for r in history)):
            binding['reason'] = '当前任务或原件有活动/未知运行，只能核对旧任务。'
            return {'native_binding': binding, 'plan_resume': resume}
        if not state.get('native_template') and not state.get('pdf_component_template'):
            from .native_template_workflow import native_source
            raw = native_source(source[1])
            if raw is None: raise ValueError('初次原生绑定需要独立Word原件')
            from .native_binding_retry import retry_feedback, same_binding_context, select_feedback_source
            proposed = {'workbench_session_id': session['session_id'], 'template_id': structure['template_id'],
                'source_revision': source[0], 'original_sha256': hashlib.sha256(raw).hexdigest(),
                'native_frozen_structure': structure, 'native_frozen_draft': draft[0] if draft else None,
                'frozen_spec_revision': (draft[0] if draft else {}).get('spec_revision'),
                'frozen_plan_hash': ((draft[0] if draft else {}).get('blueprint') or {}).get('plan_hash')}
            previous = [r[0] for r in history if r[0].get('native_bootstrap') and same_binding_context(r[0], proposed)]
            if previous:
                retry_feedback(select_feedback_source(previous), proposed)
                binding.update(can_retry=True, job_id=latest['job_id'], status=latest['status'], stage=latest['stage'])
            binding.update(eligible=True, reason='先验证原件等价性，再进行一次原版式绑定；可能产生模型费用。')
        if planning:
            plan = draft[0].get('blueprint') or {}
            validate_plan(session, draft[0], planning[0], workflow.get('plan_id'), plan.get('plan_hash'))
            from services.exam.template_generation import verify_current_template
            try:
                verify_current_template(draft[0]['spec'], plan.get('template_snapshot'), exam_id=session['exam_id'])
            except ValueError:
                from .plan_native_overlay import make_native_overlay
                make_native_overlay(session, draft[0]['spec'], plan, source[1])
            mode = 'native' if state.get('native_template') else 'reference'
            freeze_layout(session, source[1], mode)
            resume.update(eligible=True, plan_job_id=planning[0]['job_id'], plan_hash=plan['plan_hash'],
                layout_mode=mode, reason='复用已完成蓝图，按已验证原版式生成题目；不会重新规划。')
    except Exception:  # Missing eligibility must not break the existing session read.
        if not binding['eligible']:
            binding['reason'] = '原件、冻结版本或旧运行证据尚未满足绑定条件；请先核对。'
    return {'native_binding': binding, 'plan_resume': resume}
