"""SQL write helpers for phase-1 batch manifest persistence."""
import json


def persist_manifest(
    conn,
    *,
    manifest_id: str,
    sid: str,
    owner_id: str,
    mode: str,
    next_revision: int,
    saved_values: dict,
    source_epoch: str,
    source_state: dict,
    selection_hash: str | None,
    template_ref: dict | None,
    manifest_hash: str,
    persisted_rows: list[dict],
) -> None:
    conn.execute(
        'INSERT INTO exam_batch_manifests(manifest_id,source_session_id,owner_id,mode,status,'
        'manifest_revision,common_values,source_epoch,source_state,curriculum_selection_hash,'
        'template_ref,manifest_hash) VALUES (%s,%s,%s,%s,\'ACTIVE\',%s,%s::jsonb,%s,%s::jsonb,%s,%s::jsonb,%s) '
        'ON CONFLICT(source_session_id) DO UPDATE SET mode=EXCLUDED.mode,status=\'ACTIVE\','
        'manifest_revision=EXCLUDED.manifest_revision,common_values=EXCLUDED.common_values,'
        'source_epoch=EXCLUDED.source_epoch,source_state=EXCLUDED.source_state,'
        'curriculum_selection_hash=EXCLUDED.curriculum_selection_hash,template_ref=EXCLUDED.template_ref,'
        'manifest_hash=EXCLUDED.manifest_hash,updated_at=now()',
        (
            manifest_id, sid, owner_id, mode, next_revision,
            json.dumps(saved_values, ensure_ascii=False),
            source_epoch, json.dumps(source_state, ensure_ascii=False),
            selection_hash, json.dumps(template_ref) if template_ref else None, manifest_hash,
        ),
    )
    conn.execute('DELETE FROM exam_batch_manifest_rows WHERE manifest_id=%s', (manifest_id,))
    for row in persisted_rows:
        conn.execute(
            'INSERT INTO exam_batch_manifest_rows(row_id,manifest_id,group_id,group_mode,position,title,variant_label,'
            'scope_node_ids,derived_selection,overrides,validation_issues) '
            'VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb)',
            (
                row['row_id'], manifest_id, row.get('group_id'), row.get('group_mode'),
                row['position'], row['title'], row['variant_label'],
                json.dumps(row['scope_node_ids'], ensure_ascii=False),
                json.dumps(row['derived_selection'], ensure_ascii=False) if row['derived_selection'] is not None else None,
                json.dumps(row['overrides'], ensure_ascii=False),
                json.dumps(row['validation_issues'], ensure_ascii=False),
            ),
        )


def mark_manifest_cleared(conn, manifest_id: str) -> None:
    conn.execute(
        "UPDATE exam_batch_manifests SET status='CLEARED',manifest_revision=manifest_revision+1,updated_at=now() "
        'WHERE manifest_id=%s',
        (manifest_id,),
    )
    conn.execute('DELETE FROM exam_batch_manifest_rows WHERE manifest_id=%s', (manifest_id,))
