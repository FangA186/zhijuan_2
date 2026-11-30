"""Option 1B canonical visual auto-audit & MCP tool-calling repair loop."""
from .canonical_student_word import DOCX_MEDIA, public_content, read_candidate_asset
from .layout_checkpoint import render_checkpoint
from .layout_override_store import save_layout_override
from .layout_pdf_fallback import PdfConversionError, convert_and_check_pdf
from .layout_review_history import append_audit
from .layout_review_state import build_visual_review, merge_usage
from services.word_layout_agent.runner import run_word_layout_agent


def reviewed_canonical_layout(job, data, source, compiled, output, store, runtime,
                              update, emit, jobs, job_id, drafts):
    """Run bounded AI visual audit + MCP layout repair on a canonical Word preview."""
    rounds = int(job.get('repair_rounds') or 0)
    usage = job.get('review_usage') or (job.get('visual_review') or {}).get('usage') or {}
    candidate = output['candidate_sha256']
    audit = list(job.get('review_audit') or [])
    output.pop('review_pdf_bytes', None)
    content = public_content(data['content'])
    scoring = None if data.get('scoring_not_applicable') else data.get('scoring')
    files = {a['media_type']: a for a in output.get('previews', [])}
    working_docx = read_candidate_asset(files, DOCX_MEDIA, store)
    rev = data['content']['revision']

    def persist(status, issues, reason=None):
        nonlocal job
        state = build_visual_review(
            status=status, applied_repair_rounds=rounds, issues=issues,
            candidate_sha256=candidate, content_revision=rev,
            usage=usage, can_continue=False, blocked_reason=reason,
        )
        job = update(
            **render_checkpoint(job, output, compiled, rounds),
            visual_review=state, repair_rounds=rounds,
            review_usage=usage, review_audit=list(audit), review_issues=list(issues),
        )
        return state

    def finish(status, error, visual):
        result = {**output, 'compiled': compiled, 'visual_review': visual, 'review_audit': list(audit)}
        return drafts.finish_layout(job, status, error, result)

    persist('RUNNING', [])
    adapter = getattr(runtime, 'adapter', None) if runtime is not None else None
    task_ref = f"{job_id}:word_layout:{rounds + 1}"
    res = run_word_layout_agent(
        source, working_docx, content, data['spec'],
        mode='auto_review', scoring=scoring, adapter=adapter, task_ref=task_ref,
        budget_group_id=job.get('budget_group_id'),
        emit_event=emit,
        cancellation_requested=lambda: jobs.get_by_job_id(job_id)['status'] != 'RUNNING',
        include_source_pages=True,
    )
    usage = merge_usage(usage, res.get('usage') or {})
    issues = [
        {'page': it.get('page'), 'message': it.get('description') or '', 'source': 'AI',
         'severity': it.get('severity') or 'MEDIUM', 'code': it.get('code') or 'LAYOUT'}
        for it in (res.get('issues') or []) if isinstance(it, dict)
    ]
    if res.get('tool_audit'):
        audit = append_audit(audit, [res['tool_audit']], job_id=job_id,
                             candidate=candidate, revision=rev, rounds=rounds)

    if res['status'] == 'UNKNOWN':
        visual = persist('UNKNOWN', issues, reason='视觉版式巡检状态待核对，未自动重发')
        return finish('RECONCILING', '视觉版式巡检状态待核对，未自动重发', visual)

    if res['status'] == 'FAILED':
        reason = 'AI 版式巡检未完成，已保留原可打印版式：' + str(res.get('error_code') or '')[:120]
        if output['quality'].get('status') == 'PASS':
            return finish('COMPLETED', None, persist('REVIEW', issues, reason=reason))
        return finish('FAILED', reason, persist('BLOCKED', issues, reason=reason))

    if res['changed']:
        updated_docx = res['docx']
        word_asset = store.save('draft-layout-' + job['session_id'], 'layout-preview.docx', updated_docx)
        warnings = []
        try:
            new_output = convert_and_check_pdf(
                source, updated_docx, word_asset, content, data, compiled, store, warnings,
                canonical=True, scoring=scoring, previews=None, session_id=job['session_id'],
            )
        except PdfConversionError as exc:
            visual = persist('REVIEW', issues, reason=f'版式已优化但 PDF 转换失败：{exc.reason[:200]}')
            return finish('FAILED', f'版式已优化但 PDF 转换失败：{exc.reason[:200]}', visual)
        new_output.pop('review_pdf_bytes', None)
        output, candidate = new_output, new_output['candidate_sha256']
        rounds += 1
        try:
            if hasattr(drafts, 'psycopg') and hasattr(drafts, 'dsn'):
                save_layout_override(
                    drafts, job['session_id'], None, rev,
                    data.get('scoring_revision') or 0, updated_docx,
                    res.get('summary') or 'AI 自动巡检已完成版式优化', store=store,
                )
        except Exception:
            pass

    if output['quality'].get('status') != 'PASS':
        visual = persist('BLOCKED', issues, reason='版式机械校验未通过，不能标记为 PASS')
        return finish('FAILED', '预览文件未通过校验', visual)
    final_visual_status = 'REVIEW' if res['status'] == 'REVIEW' else 'PASS'
    return finish('COMPLETED', None, persist(final_visual_status, issues))
