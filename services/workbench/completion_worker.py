"""Planner field completion before existing strict blueprint admission."""
from datetime import datetime, timedelta, timezone
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository, WorkbenchConflict
from services.workbench.template_completion import apply_completion
from services.workbench.completion_runtime import TemplateCompletionRuntime


def _context(repo, job):
    from services.api.store import store_for_exam
    session = WorkbenchRepository(repo).get(job['session_id'])
    request = job['template_completion']
    if (not session or session['state'].get('structure') != request['structure']
            or session['state'].get('task', {}).get('id') != job['job_id']
            or store_for_exam(session['exam_id']).get_spec_revision() != job['base_spec_revision']):
        raise WorkbenchConflict('补齐期间模板或当前任务已变化，未应用旧结果')
    return session


def _apply(repo, job, proposal):
    from .blank_template import try_store_blank_files
    from .generation_workflow import GenerationWorkflowService
    from .command_worker import _finish, _replace
    request = job['template_completion']
    resolved = apply_completion(request['structure'], proposal,
        expected_total_score_x100=request['args']['changes'].get('total_score_x100'))
    resolved['version'] += 1
    session = _context(repo, job)
    layout = session['state'].get('reference_layout')
    from .native_template_workflow import recompile_structure
    from services.template_documents.repository import TemplateDocumentRepository
    native = recompile_structure(session['state'].get('native_template'), request['structure'], resolved,
        TemplateDocumentRepository(repo).get_source_bundle(resolved['template_id']) or {})
    artifacts, fit_report = try_store_blank_files(resolved, layout,
        preview=bool(layout and layout.get('status') != 'LOCKED'))
    workbench = WorkbenchRepository(repo)
    if not workbench.save_structure(job['session_id'], session['version'], resolved,
            [{'template_id': resolved['template_id'], 'asset': item, 'kind': item['kind']} for item in artifacts],
            render_fit_report=fit_report, native_template=native,
            expected_spec_revision=job['base_spec_revision']):
        raise WorkbenchConflict('工作会话不存在，补齐结果未保存')
    _replace(repo, job['job_id'], completed_fields=proposal['template_completion'],
             completion_summary=proposal['summary'])
    session = workbench.get(job['session_id'])
    session['structure'] = session['state']['structure']
    from .completion_followup import advance_after_completion
    result = advance_after_completion(repo, workbench, session, job, request)
    status, summary, invalidated, task, action, undo = result
    render_summary = '已生成参考版式空白模板。' if fit_report.get('status') == 'FIT' else \
        '版式未锁定或空间待确认，未生成空白模板文件。'
    _finish(repo, job, status, 'AI已补齐未知题型和分值并通过总分校验。' + render_summary + summary,
            invalidated, task, action, undo)


def _reconcile_expired(job, attempts, grace_seconds=120, max_attempts=20):
    """A reconcile loop must end even when the upstream run never settles."""
    if attempts >= max_attempts:
        return True
    raw = job.get('deadline_utc')
    if not raw:
        return False
    try:
        due = datetime.fromisoformat(str(raw).replace('Z', '+00:00'))
    except ValueError:
        return False
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) > due + timedelta(seconds=grace_seconds)


def run_template_completion(job_id, *, repository=None, runtime=None, reconcile=False):
    from .command_worker import _replace, _finish, _reconciling_diagnostic
    repo = repository or PostgresJobRepository()
    job = repo.get_by_job_id(job_id)
    expected_status = 'RECONCILING' if reconcile else 'QUEUED'
    if not job or not job.get('template_completion') or job['status'] != expected_status:
        return
    try:
        session = _context(repo, job)
    except WorkbenchConflict as exc:
        _finish(repo, job, 'CONFLICT', str(exc))
        return
    agent = runtime or TemplateCompletionRuntime()
    if not reconcile:
        from .completion_execution_window import execution_window
        try: window = execution_window(job)
        except ValueError as exc:
            _finish(repo,job,'FAILED',str(exc),diagnostic_code='TEMPLATE_COMPLETION_QUEUE_EXPIRED')
            return
        version = job['version']
        job = {**job, 'status': 'RUNNING', 'stage': 'planning', 'version': version + 1,
               'started_at': datetime.now(timezone.utc).isoformat(), **window}
        try:
            job = repo.replace(job, version)
        except RuntimeError:
            return

    def cancelled():
        latest = repo.get_by_job_id(job_id) or {}
        current = WorkbenchRepository(repo).get(job['session_id'])
        return (latest.get('stop_requested') or latest.get('status') not in {'RUNNING', 'RECONCILING'}
                or not current or current['state'].get('structure') != job['template_completion']['structure']
                or current['state'].get('task', {}).get('id') != job_id)

    def emit(event):
        if event.get('event') == 'hermes_run_admitted':
            _replace(repo, job_id, hermes_run_id=event.get('run_id'), hermes_output_valid=None)
        elif event.get('event') == 'hermes_run_completed':
            _replace(repo, job_id, hermes_output_valid=event.get('output_valid') is True,
                     usage=event.get('usage') or {})

    try:
        if reconcile:
            result = agent.reconcile(job, session, job['template_completion']['teacher_text'])
        else:
            result = agent.run(job, session, job['template_completion']['teacher_text'], emit, cancelled)
        _replace(repo, job_id, usage=dict(result.usage))
        from .control_fence import settle_interruption
        if settle_interruption(repo, job, result): return
        if result.error_code == 'DEADLINE_EXPIRED_BEFORE_ADMISSION':
            _finish(repo, job, 'FAILED', '规划补齐在调用模型前已超过任务期限；没有开始命题。',
                    diagnostic_code='TEMPLATE_COMPLETION_DEADLINE_EXPIRED')
            return
        if result.status in {'UNKNOWN', 'TIMED_OUT'}:
            attempts = int(job.get('reconcile_attempts') or 0) + (1 if reconcile else 0)
            if reconcile and _reconcile_expired(job, attempts):
                _finish(repo, job, 'FAILED',
                        '规划补齐对账超时：上游结果始终未确认；未重发模型调用，请稍后重新提交。',
                        diagnostic_code='TEMPLATE_COMPLETION_RECONCILE_TIMEOUT')
                return
            _replace(repo, job_id, status='RECONCILING', stage='reconciling',
                     reconcile_attempts=attempts,
                     error='规划补齐结果未知，保留同一run只读对账，不会重新调用模型')
            if not reconcile:
                _reconciling_diagnostic(repo, job, 'TEMPLATE_COMPLETION_RECONCILING')
            return
        if result.status != 'SUCCEEDED' or result.payload is None:
            _finish(repo, job, 'FAILED', '规划AI未返回可用的模板补齐结果；没有开始命题。',
                    diagnostic_code='TEMPLATE_COMPLETION_FAILED')
            return
        if cancelled():
            raise WorkbenchConflict('规划补齐已取消或会话已变化，结果未应用')
        _replace(repo, job_id, completion_proposal=result.payload)
        _apply(repo, job, result.payload)
    except WorkbenchConflict as exc:
        _finish(repo, job, 'CONFLICT', str(exc))
    except ValueError as exc:
        _finish(repo, job, 'FAILED', str(exc), diagnostic_code='TEMPLATE_COMPLETION_INVALID')
    except Exception:
        current = repo.get_by_job_id(job_id) or {}
        if current.get('hermes_run_id') and current.get('hermes_output_valid') is None:
            _replace(repo, job_id, status='RECONCILING', stage='reconciling', error='规划补齐调用结果未知')
            if not reconcile:
                _reconciling_diagnostic(repo, job, 'TEMPLATE_COMPLETION_RECONCILING')
        else:
            _finish(repo, job, 'FAILED', '补齐结果应用失败；已有结果保留，未重发模型。',
                    diagnostic_code='TEMPLATE_COMPLETION_APPLY_FAILED')
