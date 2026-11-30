"""Read immutable generation sources and the exact applied scoring instruction."""
def review_context(conn, sid, content_revision, scoring_revision):
    previous = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'session_id'=%s "
        "AND snapshot->>'job_kind'='draft_generation' AND snapshot->>'status'='COMPLETED' "
        "ORDER BY (snapshot->>'created_at')::timestamptz DESC LIMIT 1", (sid,)).fetchone()
    sources = (previous[0].get('input', {}) if previous else {}).get('sources', [])
    operation = conn.execute("SELECT operation_id FROM draft_first_operations WHERE session_id=%s "
        "AND intent='SCORING' AND status='COMPLETED' AND base_content_revision=%s "
        "AND result->>'scoring_revision'=%s ORDER BY updated_at DESC LIMIT 1",
        (sid, content_revision, str(scoring_revision))).fetchone()
    instruction = None
    if operation:
        row = conn.execute("SELECT snapshot->'input'->'request'->>'instruction' FROM generation_jobs "
            "WHERE snapshot->>'job_id'=%s AND snapshot->>'session_id'=%s", (operation[0], sid)).fetchone()
        if row: instruction = row[0]
    return {'sources': sources, 'applied_scoring_instruction': instruction,
            'review_stage': 'student_draft_before_teacher_answers',
            'scoring_context_rule': '当前scoring是用户已应用的方案；applied_scoring_instruction为其对应请求。初始spec中的暂不评分是历史阶段，不得覆盖后续明确的评分操作。'}
