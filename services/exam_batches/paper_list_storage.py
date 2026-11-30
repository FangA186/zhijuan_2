"""SQL helpers for Step-1 paper list groups persistence."""
import json
from uuid import uuid4


def insert_group_row(conn, sid: str, owner_id: str, position: int, data: dict) -> str:
    gid = f'plg_{uuid4().hex[:16]}'
    conn.execute(
        'INSERT INTO exam_paper_list_groups(group_id,source_session_id,owner_id,position,mode,'
        'paper_count,title,curriculum_selection,unit_node_ids,unit_summaries,reference_file,'
        'attachments,prompt_text,group_settings) VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,'
        '%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s::jsonb)',
        (
            gid, sid, owner_id, position, data['mode'], data['paper_count'], data['title'],
            json.dumps(data['curriculum_selection'], ensure_ascii=False) if data['curriculum_selection'] is not None else None,
            json.dumps(data['unit_node_ids'], ensure_ascii=False),
            json.dumps(data['unit_summaries'], ensure_ascii=False),
            json.dumps(data['reference_file'], ensure_ascii=False) if data['reference_file'] is not None else None,
            json.dumps(data['attachments'], ensure_ascii=False),
            data['prompt_text'],
            json.dumps(data['group_settings'], ensure_ascii=False),
        ),
    )
    return gid


def update_group_row(conn, group_id: str, data: dict) -> None:
    conn.execute(
        'UPDATE exam_paper_list_groups SET mode=%s,paper_count=%s,title=%s,curriculum_selection=%s::jsonb,'
        'unit_node_ids=%s::jsonb,unit_summaries=%s::jsonb,reference_file=%s::jsonb,'
        'attachments=%s::jsonb,prompt_text=%s,group_settings=%s::jsonb,updated_at=now() WHERE group_id=%s',
        (
            data['mode'], data['paper_count'], data['title'],
            json.dumps(data['curriculum_selection'], ensure_ascii=False) if data['curriculum_selection'] is not None else None,
            json.dumps(data['unit_node_ids'], ensure_ascii=False),
            json.dumps(data['unit_summaries'], ensure_ascii=False),
            json.dumps(data['reference_file'], ensure_ascii=False) if data['reference_file'] is not None else None,
            json.dumps(data['attachments'], ensure_ascii=False),
            data['prompt_text'], json.dumps(data['group_settings'], ensure_ascii=False), group_id,
        ),
    )


def resequence_positions(conn, sid: str) -> None:
    ids = [r[0] for r in conn.execute(
        'SELECT group_id FROM exam_paper_list_groups WHERE source_session_id=%s ORDER BY position',
        (sid,),
    ).fetchall()]
    for idx, gid in enumerate(ids):
        conn.execute('UPDATE exam_paper_list_groups SET position=%s WHERE group_id=%s', (10_000 + idx, gid))
    for idx, gid in enumerate(ids):
        conn.execute('UPDATE exam_paper_list_groups SET position=%s WHERE group_id=%s', (idx, gid))
