"""Reuse an already-produced answer source for identical artifact inputs only."""
import copy


def cached_teacher_source(conn, sid, frozen):
    rows = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'session_id'=%s "
        "AND snapshot->>'job_kind'='draft_artifact' AND snapshot ? 'teacher_source' "
        "AND snapshot->>'status' IN ('COMPLETED','PARTIAL_FAILED') "
        "ORDER BY (snapshot->>'created_at')::timestamptz DESC LIMIT 10", (sid,)).fetchall()
    for (previous,) in rows:
        source = previous.get('teacher_source')
        if not isinstance(source, dict) or not isinstance(source.get('items'), list):
            continue
        old = previous.get('input', {})
        from .answer_dependencies import answer_dependencies
        current = answer_dependencies(frozen)
        exact = all(old.get(key) == frozen.get(key) for key in ('content','scoring','spec','assets','confirmation_id'))
        if exact or (current is not None and answer_dependencies(old) == current):
            from .render_teacher import teacher_answers_docx
            try:
                teacher_answers_docx(frozen['content'], frozen['spec'], frozen.get('scoring'), source)
            except (ValueError, KeyError, TypeError):
                continue
            return {'teacher_source': copy.deepcopy(source), 'teacher_source_reused_from': previous['job_id']}
    return {}
