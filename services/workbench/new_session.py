"""Initialize newly created UI sessions atomically; never upgrade existing IDs."""
import json


def insert_session(conn, session_id, exam_id, *, draft_first=False):
    state = ({'workflow_mode': 'draft_first_v1', 'draft_first': {
        'status': 'EMPTY', 'content_revision': 0, 'scoring_revision': 0}}
        if draft_first else {})
    if draft_first:
        from services.material_understanding.storage import pending
        state['material_understanding'] = pending()
    created = conn.execute(
        "INSERT INTO workbench_sessions(session_id,exam_id,title,snapshot) "
        "VALUES (%s,%s,'新建试卷',%s::jsonb) ON CONFLICT(session_id) DO NOTHING RETURNING session_id",
        (session_id, exam_id, json.dumps(state))).fetchone()
    if created and draft_first:
        conn.execute("INSERT INTO draft_first_sessions(session_id,mode,spec,legacy_snapshot) "
            "VALUES (%s,'draft_first_v1','{}'::jsonb,'{}'::jsonb)", (session_id,))
    return session_id
