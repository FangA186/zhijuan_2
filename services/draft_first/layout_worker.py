"""Bounded semantic mapping plus durable AI visual review and tool repair."""
from hashlib import sha256
from services.api.repositories import PostgresJobRepository
from services.template_search.storage import TemplateFileStore
from .repository import DraftRepository
from .repository_base import now
from .layout_review_state import build_visual_review
from .layout_preview import Stop, build_preview as _build_preview, prepare_binding as _prepare_binding
from .layout_pdf_fallback import PdfConversionError
from .layout_review_loop import reviewed_layout


def run_layout_job(job_id, *, repository=None, runtime=None):
    jobs = repository or PostgresJobRepository()
    drafts, store = DraftRepository(jobs), TemplateFileStore()
    job = jobs.get_by_job_id(job_id)
    if not job or job['status'] != 'QUEUED':
        return
    job = jobs.replace({**job, 'status': 'RUNNING', 'started_at': now()}, job['version'])
    data = job['input']

    def update(**values):
        nonlocal job
        latest = jobs.get_by_job_id(job_id)
        if latest['status'] != 'RUNNING' or latest.get('stop_requested') or latest.get('control_interrupt'):
            raise ValueError('版式任务已停止；候选不应用')
        job = jobs.replace({**latest, **values}, latest['version'])
        return job

    def emit(event):
        if event.get('event') in {'run_admitted', 'hermes_run_admitted'}:
            update(hermes_run_id=event.get('run_id') or event.get('session_id'))

    try:
        source = store.read(data['source']['storage_key'])
        if sha256(source).hexdigest() != data['source']['sha256']:
            raise ValueError('冻结原Word已改变')
        if data.get('format') == 'word':
            from .layout_word_only import run_word_only
            return run_word_only(job, data, source, store, update, drafts)
        if job.get('job_kind') == 'draft_layout' and not data.get('canonical_student_word'):
            return drafts.finish_layout(job, 'FAILED', '版式准备已更新，请重新准备当前试卷的预览')
        try:
            compiled = _prepare_binding(job, data, source, runtime, update, emit, jobs, job_id)
        except Stop as stop:
            return drafts.finish_layout(job, stop.status, stop.error)
        try:
            output = _build_preview(job, data, source, compiled, store)
        except PdfConversionError as exc:
            update(stage='rendering', compiled_candidate=compiled)
            visual = build_visual_review(status='BLOCKED',
                                         applied_repair_rounds=int(job.get('repair_rounds') or 0),
                                         issues=[], candidate_sha256=exc.partial_result['candidate_sha256'],
                                         content_revision=data['content']['revision'], usage={},
                                         blocked_reason='PDF 转换失败，可先查看或下载 Word 预览')
            return drafts.finish_layout(
                job, 'FAILED',
                f'Word 预览已生成，PDF 转换失败：{exc.reason[:300]}；可先查看或下载 Word，或刷新重试 PDF。',
                {**exc.partial_result, 'visual_review': visual},
            )
        except (ValueError, KeyError, TypeError) as exc:
            update(stage='rendering', compiled_candidate=compiled)
            visual = build_visual_review(status='BLOCKED',
                                         applied_repair_rounds=int(job.get('repair_rounds') or 0),
                                         issues=[], candidate_sha256=None,
                                         content_revision=data['content']['revision'], usage={},
                                         blocked_reason='文件渲染失败，未进入视觉复核')
            return drafts.finish_layout(job, 'FAILED', '版式映射已完成，文件渲染失败：' + str(exc)[:1500],
                                        {'compiled': compiled, 'previews': [], 'quality': {'status': 'FAIL'},
                                         'visual_review': visual})
        except OSError:
            update(stage='rendering', compiled_candidate=compiled)
            raise
        from .layout_checkpoint import render_checkpoint
        job = update(**render_checkpoint(job, output, compiled, int(job.get('repair_rounds') or 0)))
        if data.get('skip_visual_review'):
            output.pop('review_pdf_bytes', None)
            can_review = output['quality']['status'] == 'PASS'
            visual = build_visual_review(
                status='PAUSED', applied_repair_rounds=int(job.get('repair_rounds') or 0),
                issues=[], candidate_sha256=output['candidate_sha256'],
                content_revision=data['content']['revision'], usage=job.get('review_usage') or {},
                can_continue=can_review,
                blocked_reason=('继续复核会消耗模型 tokens，需明确确认' if can_review else '预览文件未通过校验'))
            job = update(visual_review=visual, repair_rounds=int(job.get('repair_rounds') or 0))
            return drafts.finish_layout(job, 'PAUSED', None,
                                        {**output, 'compiled': compiled, 'visual_review': visual,
                                         'review_audit': job.get('review_audit') or []})
        reviewed_layout(job, data, source, compiled, output, store, runtime,
                        update, emit, jobs, job_id, drafts)
    except Exception as exc:
        latest = jobs.get_by_job_id(job_id)
        if latest and latest['status'] == 'RUNNING':
            attempt = (latest.get('attempts') or [{}])[-1]
            uncertain = attempt.get('status') in {'DISPATCHING', 'UNKNOWN', 'TIMED_OUT'}
            message = '运行状态待核对，未自动重发；' if uncertain else '本地处理失败，可重建预览；'
            result = latest.get('preview_candidate')
            if result:
                visual = {**latest.get('visual_review', {}), 'status': 'UNKNOWN' if uncertain else 'BLOCKED',
                          'can_continue': False, 'blocked_reason': message + type(exc).__name__}
                result = {**result, 'visual_review': visual, 'review_audit': latest.get('review_audit') or []}
            drafts.finish_layout(latest, 'RECONCILING' if uncertain else 'FAILED',
                                 message + type(exc).__name__, result)
