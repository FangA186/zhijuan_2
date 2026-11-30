"""Batch-grouped history projection so source and child sessions fold cleanly."""
from services.draft_first.repository_base import DraftRepositoryBase
from services.workbench.session_names import DISPLAY_NAME_SQL


def list_grouped_history(owner_id: str, *, jobs=None) -> dict:
    repo = DraftRepositoryBase(jobs)
    with repo.psycopg.connect(repo.dsn) as conn:
        sessions = conn.execute(
            f'SELECT session_id, exam_id, {DISPLAY_NAME_SQL}, version, updated_at '
            'FROM workbench_sessions ORDER BY updated_at DESC'
        ).fetchall()
        session_map = {
            r[0]: {'session_id': r[0], 'exam_id': r[1], 'title': r[2], 'version': r[3], 'updated_at': r[4].isoformat()}
            for r in sessions
        }
        try:
            runs = conn.execute(
                'SELECT run_id, source_session_id, mode, status, frozen_manifest, created_at, updated_at '
                'FROM exam_batch_runs WHERE owner_id=%s ORDER BY updated_at DESC',
                (owner_id,),
            ).fetchall()
            item_rows = conn.execute(
                'SELECT run_id, item_id, position, title, variant_label, child_session_id, status '
                'FROM exam_batch_run_items ORDER BY position'
            ).fetchall()
        except Exception as exc:
            if getattr(exc, 'sqlstate', None) == '42P01':
                return {'batches': [], 'standalone': list(session_map.values())}
            raise

    items_by_run: dict[str, list[dict]] = {}
    grouped_session_ids: set[str] = set()
    for run_id, item_id, pos, title, variant, child_sid, status in item_rows:
        grouped_session_ids.add(child_sid)
        child_meta = session_map.get(child_sid) or {}
        items_by_run.setdefault(run_id, []).append({
            'item_id': item_id,
            'position': pos,
            'title': child_meta.get('title') or title,
            'variant_label': variant,
            'child_session_id': child_sid,
            'status': status,
            'version': child_meta.get('version', 1),
            'updated_at': child_meta.get('updated_at', ''),
        })

    batches = []
    for run_id, source_sid, mode, status, frozen_manifest, created_at, updated_at in runs:
        grouped_session_ids.add(source_sid)
        common = (frozen_manifest or {}).get('common_values') or {}
        batches.append({
            'run_id': run_id,
            'source_session_id': source_sid,
            'title': str(common.get('title') or (session_map.get(source_sid) or {}).get('title') or '多卷批次'),
            'mode': mode,
            'status': status,
            'created_at': created_at.isoformat(),
            'updated_at': updated_at.isoformat(),
            'items': items_by_run.get(run_id, []),
        })

    standalone = [item for sid, item in session_map.items() if sid not in grouped_session_ids]
    return {'batches': batches, 'standalone': standalone}
