"""Retain bounded, candidate-bound visual evidence across repair jobs."""
from copy import deepcopy
from services.workbench.repository import WorkbenchConflict

MAX_AUDIT_BATCHES = 400  # 51 passes × at most 6 batches, plus rebuild reviews.


def inherited_history(job):
    result = job.get('result') or {}
    review = result.get('visual_review') or job.get('visual_review') or {}
    return {'review_issues': deepcopy(review.get('issues') or []),
            'render_history': deepcopy(job.get('render_history') or []),
            'review_audit': deepcopy(job.get('review_audit') or result.get('review_audit') or []),
            'review_usage': deepcopy(job.get('review_usage') or review.get('usage') or {})}


def append_audit(existing, entries, *, job_id, candidate, revision, rounds):
    return [*existing, *[{**deepcopy(entry), 'job_id': job_id,
                         'candidate_sha256': candidate, 'content_revision': revision,
                         'applied_repair_rounds': rounds} for entry in entries]]


def assert_fresh_admission(conn, sid, content, source_hash):
    """Under the session lock, changing keys/formats cannot reset review history."""
    import json
    row = conn.execute(
        "SELECT snapshot FROM generation_jobs WHERE snapshot->>'session_id'=%s "
        "AND snapshot->>'job_kind'='draft_layout' "
        "AND COALESCE(snapshot->'input'->>'format','word_pdf')='word_pdf' "
        "AND snapshot->'input'->'content'=%s::jsonb "
        "AND snapshot->'input'->'source'->>'sha256'=%s "
        "AND (snapshot ? 'visual_review' OR snapshot->'result' ? 'visual_review') LIMIT 1",
        (sid, json.dumps(content, ensure_ascii=False), source_hash)).fetchone()
    if row:
        raise WorkbenchConflict('当前内容已有版式复核记录，请读取现有任务；暂停后须明确确认继续，不能新建重置轮次')


def assert_latest_review(conn, sid, previous):
    """Old completed/paused jobs cannot replace a later review of the same input."""
    import json
    data = previous['input']
    row = conn.execute(
        "SELECT snapshot->>'job_id' FROM generation_jobs WHERE snapshot->>'session_id'=%s "
        "AND snapshot->>'job_kind'='draft_layout' "
        "AND COALESCE(snapshot->'input'->>'format','word_pdf')='word_pdf' "
        "AND snapshot->'input'->'content'=%s::jsonb "
        "AND snapshot->'input'->'source'->>'sha256'=%s "
        "ORDER BY snapshot->>'created_at' DESC LIMIT 1",
        (sid, json.dumps(data['content'], ensure_ascii=False), data['source']['sha256'])).fetchone()
    if row and row[0] != previous['job_id']:
        raise WorkbenchConflict('已有更新的版式任务，请刷新后处理当前候选，不能从旧任务重置轮次')
