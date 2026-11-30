"""Pure binding checks for an explicit visual-repair continuation."""
from services.workbench.repository import WorkbenchConflict

MANUAL_ROUNDS = 3
AUTO_ROUNDS = 2


def needs_local_redraw(job):
    """A finished render can be redrawn locally when its renderer has been replaced."""
    from .layout_versions import RENDERER_VERSION
    result = job.get('result') or {}
    compiled = result.get('compiled') or {}
    review = result.get('visual_review') or {}
    return (job.get('status') == 'PAUSED' and job.get('job_kind') == 'draft_layout'
            and (job['input'].get('format') or 'word_pdf') == 'word_pdf'
            and review.get('status') == 'PAUSED' and review.get('can_continue') is True
            and bool(result.get('candidate_sha256'))
            and review.get('candidate_sha256') == result['candidate_sha256']
            and bool(compiled.get('renderer')) and compiled['renderer'] != RENDERER_VERSION
            and isinstance(compiled.get('proposal'), dict))


def rebuild_binding(job, authorize_model):
    """A rebuild inherits the applied repair budget and never spends an unapproved call."""
    if not job or job.get('job_kind') != 'draft_layout':
        raise ValueError('版式重建缺少可复用的原任务')
    if job.get('status') not in {'COMPLETED', 'FAILED'} and not (
            authorize_model is False and job.get('status') == 'PAUSED'):
        raise ValueError('只能重建本会话已确定结果的映射，未知运行不能重发')
    review = (job.get('result') or {}).get('visual_review') or job.get('visual_review') or {}
    applied = int(review.get('applied_repair_rounds') or job.get('repair_rounds') or 0)
    limit = int(job.get('repair_limit') or
                (applied + MANUAL_ROUNDS if job.get('manual_authorized') else AUTO_ROUNDS))
    return {'repair_rounds': applied, 'repair_limit': limit,
            'skip_visual_review': authorize_model is not True}


def continuation_binding(job, current_content, content_revision, candidate_sha256):
    """A continuation must match the paused candidate, content and version."""
    if not job or job.get('job_kind') != 'draft_layout' or job.get('status') != 'PAUSED':
        raise WorkbenchConflict('只有已暂停的版式任务可继续复核')
    review = (job.get('result') or {}).get('visual_review') or job.get('visual_review') or {}
    if review.get('status') != 'PAUSED' or review.get('can_continue') is not True:
        raise WorkbenchConflict('当前版式任务不可继续，需核对问题或重新生成')
    if needs_local_redraw(job):
        raise WorkbenchConflict('版式已更新，请先刷新预览再继续复核')
    if type(content_revision) is not int or content_revision < 1:
        raise WorkbenchConflict('继续复核需要当前内容版本')
    if not isinstance(candidate_sha256, str) or len(candidate_sha256) != 64:
        raise WorkbenchConflict('继续复核需要当前候选文件哈希')
    candidate = review.get('candidate_sha256')
    result_candidate = (job.get('result') or {}).get('candidate_sha256')
    if candidate != candidate_sha256 or result_candidate not in {None, candidate_sha256}:
        raise WorkbenchConflict('候选文件已变化，请刷新后确认当前预览')
    frozen = (job.get('input') or {}).get('content') or {}
    if frozen.get('revision') != content_revision or frozen != current_content:
        raise WorkbenchConflict('内容已变化，旧版式候选需重新检查')
    if review.get('content_revision') != content_revision:
        raise WorkbenchConflict('视觉复核绑定的内容版本已变化')
    applied = int(review.get('applied_repair_rounds') or job.get('repair_rounds') or 0)
    return {'applied_repair_rounds': applied, 'repair_limit': applied + MANUAL_ROUNDS}
