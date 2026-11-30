"""Persistent review/repair loop for a rendered draft layout candidate."""
from .runtime import DraftRuntime, next_request
from .canonical_student_word import is_canonical
from .layout_binding_seal import seal_binding
from .layout_edit_contract import allowed_edits
from .layout_preview import build_preview, review_paths, review_reference_path
from .layout_review_state import build_visual_review, merge_usage
from .layout_visual_review import review_layout_pages
from .layout_review_history import append_audit, MAX_AUDIT_BATCHES
from .layout_checkpoint import render_checkpoint
from .layout_metrics import review_context

MAX_AUTO_REPAIRS = 2
MANUAL_ROUNDS = 3


def reviewed_layout(job, data, source, compiled, output, store, runtime, update,
                    emit, jobs, job_id, drafts):
    from .canonical_student_word import DOCX_MEDIA
    has_word = any(a.get('media_type') == DOCX_MEDIA for a in output.get('previews', []))
    if is_canonical(compiled) and has_word:
        from .layout_review_canonical import reviewed_canonical_layout
        return reviewed_canonical_layout(job, data, source, compiled, output, store, runtime,
                                         update, emit, jobs, job_id, drafts)
    rounds = int(job.get('repair_rounds') or 0)
    review_only = is_canonical(compiled)
    limit = int(job.get('repair_limit') or
                (MAX_AUTO_REPAIRS if not job.get('manual_authorized') else rounds + MANUAL_ROUNDS))
    usage = job.get('review_usage') or (job.get('visual_review') or {}).get('usage') or {}
    candidate = output['candidate_sha256']
    issues = list(job.get('review_issues') or (job.get('visual_review') or {}).get('issues') or [])
    audit = list(job.get('review_audit') or [])
    pdfs = output.pop('review_pdf_bytes', {})
    source_pdf, output_pdf = pdfs.get('source'), pdfs.get('output')
    reference_path = review_reference_path(job, source, store)

    def persist(status, can_continue=False, reason=None):
        nonlocal job
        state = build_visual_review(status=status, applied_repair_rounds=rounds, issues=issues,
            candidate_sha256=candidate, content_revision=data['content']['revision'],
            usage=usage, can_continue=can_continue, blocked_reason=reason)
        job = update(**render_checkpoint(job, output, compiled, rounds),
                     visual_review=state, repair_rounds=rounds,
                     review_usage=usage, review_audit=list(audit), review_issues=list(issues))
        return state

    def finish(status, error=None, visual=None):
        if visual is None:
            visual = persist('BLOCKED', reason=error or '版式复核未完成')
        result = {**output, 'compiled': compiled, 'visual_review': visual,
                  'review_audit': list(audit)}
        return drafts.finish_layout(job, status, error, result)

    persist('RUNNING')
    while True:
        if len(audit) + 6 > MAX_AUDIT_BATCHES:
            return finish('FAILED', '视觉复核审计容量已达上限，已停止且保留全部记录')
        try:
            contract = allowed_edits(data['content'], compiled.get('proposal'), review_only=review_only)
        except ValueError as exc:
            visual = persist('BLOCKED', reason=str(exc)[:600])
            return finish('FAILED', '视觉复核目标无效：' + str(exc)[:350], visual)
        vision = review_layout_pages(_dispatch(job, data, runtime, update, emit, jobs, job_id),
            source_pdf, output_pdf, allowed=contract,
            content_revision=data['content']['revision'], candidate_sha256=candidate,
            repair_rounds=rounds, previous_issues=issues,
            mechanical_issues=output['quality'].get('issues'),
            material_paths=review_paths(reference_path, output, store),
            render_context=review_context(data['content'], compiled, output))
        if not review_only:
            job = update(review_proposal={'candidate_sha256': candidate,
                'content_revision': data['content']['revision'], 'edits': vision['edits']})
        usage = merge_usage(usage, vision['usage'])
        issues = vision['issues']
        audit = append_audit(audit, vision.get('audit') or [], job_id=job_id,
                             candidate=candidate, revision=data['content']['revision'], rounds=rounds)
        if vision['status'] == 'UNKNOWN':
            visual = persist('UNKNOWN', reason='视觉复核结果待核对，未自动重发')
            return finish('RECONCILING', '视觉复核结果待核对，未自动重发', visual)
        if vision['status'] == 'FAILED':
            visual = persist('BLOCKED', reason='视觉复核失败：' + str(vision.get('error') or '')[:300])
            return finish('FAILED', 'AI视觉复核失败：' + str(vision.get('error') or '未知原因')[:350], visual)
        if review_only and vision['edits']:
            return finish('FAILED', '原卷视觉复核只可报告问题')
        if vision['status'] == 'PASS':
            if output['quality'].get('status') == 'PASS':
                visual = persist('PASS')
                return finish('COMPLETED', None, visual)
            visual = persist('BLOCKED', reason='AI复核通过但机械检查未通过，不能覆盖FAIL')
            return finish('FAILED', 'AI视觉复核通过，但机械检查未通过，不能把FAIL改为PASS', visual)
        if review_only:
            if output['quality'].get('status') == 'PASS':
                return finish('COMPLETED', None, persist('REVIEW'))
            return finish('FAILED', '预览文件未通过校验', persist('REVIEW'))
        if not vision['edits']:
            visual = persist('BLOCKED', reason='复核发现问题但未提交可应用的版式修改')
            return finish('FAILED', '视觉复核发现问题，但模型未提交允许的修改；请核对问题后重试', visual)
        if rounds >= 50:
            return finish('FAILED', '已达50轮修复安全上限，停止继续调用')
        if rounds >= limit:
            visual = persist('PAUSED', can_continue=True,
                             reason=f'已应用{rounds}轮修复仍有问题；继续复核会消耗模型tokens，需明确确认')
            return finish('PAUSED', None, visual)
        try:
            sealed = seal_binding(compiled, vision['edits'], data['content'], compiled['proposal'])
            if sealed == compiled:
                return finish('FAILED', '版式修改未产生变化，停止重复调用，请人工核对问题')
            new_output = build_preview(job, data, source, sealed, store)
        except (ValueError, KeyError, TypeError) as exc:
            visual = persist('BLOCKED', reason='视觉修改未能安全应用或重渲染失败')
            return finish('FAILED', '视觉修改未能安全应用：' + str(exc)[:350], visual)
        rounds += 1
        job = update(repair_rounds=rounds)
        pdfs = new_output.pop('review_pdf_bytes', {})
        source_pdf, output_pdf = pdfs.get('source', source_pdf), pdfs.get('output', output_pdf)
        compiled, output, candidate = new_output['compiled'], new_output, new_output['candidate_sha256']
        persist('RUNNING')


def _dispatch(job, data, runtime, update, emit, jobs, job_id):
    agent = runtime or DraftRuntime()

    def dispatch(payload):
        nonlocal job
        request = next_request(job, 'layout_visual_reviewer', payload)
        job = update(stage='reviewing', active_request=request,
               attempts=[*job['attempts'], {'task_ref': request['task_ref'], 'status': 'DISPATCHING'}])
        result = agent.run(job, None, None, emit, lambda: jobs.get_by_job_id(job_id)['status'] != 'RUNNING')
        job = update(usage={**job.get('usage', {}), request['task_ref']: dict(result.usage)},
               attempts=[*job['attempts'][:-1], {**job['attempts'][-1], 'status': result.status,
                   'error_code': (result.error_code or '').split(':')[0],
                   'engine': getattr(result, 'engine', None)}])
        return result
    return dispatch
