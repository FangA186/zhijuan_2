"""Durable PostgreSQL persistence for phase-2 exam batch runs and child sessions."""
from copy import deepcopy
import json
from uuid import uuid4
from services.draft_first.repository_base import DraftRepositoryBase, now
from services.workbench.new_session import insert_session
from services.workbench.repository import WorkbenchConflict
from .auth import assert_owner
from .frozen_snapshot import build_derived_child_input, capture_frozen_material_refs
from .repository import BatchManifestRepository
from .run_projection import project_batch_run

_RUN_COLS = (
    'run_id,manifest_id,source_session_id,owner_id,mode,manifest_revision,confirmation_nonce,'
    'manifest_hash,status,frozen_manifest,frozen_material_refs,shared_blueprint,blueprint_status,'
    'blueprint_job_id,blueprint_error,budget_tokens_limit,settled_tokens,reserved_tokens,'
    'cancel_requested,created_at,updated_at'
)
_ITEM_COLS = (
    'item_id,row_id,position,title,variant_label,child_session_id,frozen_input,status,'
    'current_job_id,attempt_count,settled_tokens,reserved_tokens,last_error,updated_at'
)


class BatchRunRepository(DraftRepositoryBase):
    def _load_run(self, conn, run_id: str, *, lock: bool = False):
        suffix = ' FOR UPDATE' if lock else ''
        run_row = conn.execute(f'SELECT {_RUN_COLS} FROM exam_batch_runs WHERE run_id=%s{suffix}', (run_id,)).fetchone()
        if not run_row:
            raise ValueError('多卷批次不存在')
        items = conn.execute(
            f'SELECT {_ITEM_COLS} FROM exam_batch_run_items WHERE run_id=%s ORDER BY position',
            (run_id,),
        ).fetchall()
        return run_row, items

    def _enqueue_dispatch_job(self, conn, run_id: str, sid: str) -> str:
        jid = f'bjob_{uuid4().hex[:16]}'
        job = {
            'job_id': jid, 'exam_id': f'batch-run:{run_id}:{jid}',
            'job_kind': 'exam_batch_dispatch', 'run_id': run_id, 'source_session_id': sid,
            'status': 'QUEUED', 'stage': 'batch_dispatch', 'version': 1,
            'created_at': now(), 'updated_at': now(),
        }
        self._insert_job(conn, job)
        return jid

    def get_run(self, run_id: str, owner_id: str) -> dict:
        with self.psycopg.connect(self.dsn) as conn:
            run_row, items = self._load_run(conn, run_id)
            assert_owner(run_row[3], owner_id)
            return project_batch_run(conn, run_row, items)

    def list_runs_for_session(self, sid: str, owner_id: str) -> list[dict]:
        with self.psycopg.connect(self.dsn) as conn:
            self._session(conn, sid)
            run_ids = [r[0] for r in conn.execute(
                'SELECT run_id FROM exam_batch_runs WHERE source_session_id=%s AND owner_id=%s ORDER BY created_at DESC',
                (sid, owner_id),
            ).fetchall()]
            result = []
            for rid in run_ids:
                run_row, items = self._load_run(conn, rid)
                result.append(project_batch_run(conn, run_row, items))
            return result

    def start_batch_run(
        self, sid: str, owner_id: str, version: int, expected_manifest_revision: int,
        key: str, budget_tokens_limit: int, authorize_model: bool,
        *, confirmation_nonce: str | None = None, reopen: bool = False,
    ) -> dict:
        if authorize_model is not True:
            raise ValueError('发起多卷生成需要明确允许 AI 调用')
        command = f'batch-run-start:{sid}:{key}'
        nonce = (f'reopen:{uuid4().hex[:12]}' if reopen else (confirmation_nonce or f'confirm_rev:{expected_manifest_revision}'))
        fingerprint = self.hash([sid, owner_id, version, expected_manifest_revision, budget_tokens_limit, nonce if not reopen else 'reopen'])
        manifest_repo = BatchManifestRepository(self.jobs)
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, fingerprint)
            if prior and prior.get('run_id'):
                run_row, items = self._load_run(conn, prior['run_id'])
                return project_batch_run(conn, run_row, items)
            exam_id, cur_ver, raw_state = self._session(conn, sid, lock=True)
            manifest_row, row_records = manifest_repo._load_manifest_and_rows(conn, sid, lock=True)
            if not manifest_row or manifest_row[3] != 'ACTIVE':
                raise ValueError('当前会话尚未保存有效的多卷清单')
            assert_owner(manifest_row[1], owner_id)
            manifest_id, mode, manifest_rev, common_values, manifest_hash = (
                manifest_row[0], manifest_row[2], manifest_row[4], manifest_row[5], manifest_row[11],
            )
            if manifest_rev != expected_manifest_revision:
                raise WorkbenchConflict('多卷清单版本已变化，请刷新后再发起')
            if not reopen:
                existing_run = conn.execute(
                    'SELECT run_id FROM exam_batch_runs WHERE manifest_id=%s AND manifest_revision=%s AND confirmation_nonce=%s',
                    (manifest_id, manifest_rev, nonce),
                ).fetchone()
                if existing_run:
                    self._command(conn, command, sid, version, fingerprint, {'run_id': existing_run[0], 'deduped': True})
                    run_row, items = self._load_run(conn, existing_run[0])
                    return project_batch_run(conn, run_row, items)
            if cur_ver != version:
                raise WorkbenchConflict('会话已变化，请刷新后再发起多卷生成')
            self._assert_idle(conn, raw_state)
            bundle = {**manifest_repo._load_session_bundle(conn, sid, raw_state, cur_ver), 'exam_id': exam_id}
            projected = manifest_repo.get_manifest(sid, owner_id)
            if not projected.get('enabled') or not projected['manifest']['ready_for_generation']:
                reason = (projected.get('manifest') or {}).get('stale_reason') or '清单存在未解决的冲突或材料已过期，请先修正保存'
                raise WorkbenchConflict(reason)

            frozen_refs = capture_frozen_material_refs(conn, bundle)
            run_id = f'brun_{uuid4().hex[:16]}'
            bp_status = 'PENDING' if mode == 'parallel_ab' else 'NOT_APPLICABLE'
            run_status = 'BLUEPRINTING' if mode == 'parallel_ab' else 'QUEUED'
            conn.execute(
                'INSERT INTO exam_batch_runs(run_id,manifest_id,source_session_id,owner_id,mode,manifest_revision,'
                'confirmation_nonce,manifest_hash,status,frozen_manifest,frozen_material_refs,blueprint_status,'
                'budget_tokens_limit) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s,%s)',
                (run_id, manifest_id, sid, owner_id, mode, manifest_rev, nonce, manifest_hash, run_status,
                 json.dumps(projected['manifest'], ensure_ascii=False),
                 json.dumps(frozen_refs, ensure_ascii=False), bp_status, budget_tokens_limit),
            )
            first_item_id = None
            for idx, rec in enumerate(row_records):
                row_id, position, title, variant_label, scope_ids, derived_sel, overrides, _issues = rec[:8]
                group_id = rec[8] if len(rec) > 8 else None
                row_dict = {
                    'row_id': row_id, 'group_id': group_id, 'position': position, 'title': title,
                    'variant_label': variant_label, 'scope_node_ids': scope_ids,
                    'derived_selection': derived_sel, 'overrides': overrides,
                    'scope_summary': projected['manifest']['rows'][idx]['scope_summary'],
                }
                child_sid = f'bchild_{uuid4().hex[:16]}'
                insert_session(conn, child_sid, child_sid, draft_first=True)
                derived = build_derived_child_input(bundle, row_dict, common_values, frozen_refs, mode=mode, run_id=run_id)
                conn.execute(
                    'UPDATE workbench_sessions SET title=%s, snapshot=%s::jsonb, updated_at=now() WHERE session_id=%s',
                    (title, json.dumps(derived['child_state'], ensure_ascii=False), child_sid),
                )
                item_id = f'bitem_{uuid4().hex[:16]}'
                if first_item_id is None:
                    first_item_id = item_id
                conn.execute(
                    'INSERT INTO exam_batch_run_items(item_id,run_id,row_id,group_id,position,title,variant_label,'
                    'child_session_id,frozen_input,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,\'PENDING\')',
                    (item_id, run_id, row_id, group_id, position, title, variant_label, child_sid,
                     json.dumps(derived['frozen_input'], ensure_ascii=False)),
                )
            if mode == 'parallel_ab':
                conn.execute(
                    "INSERT INTO exam_batch_outbox(dispatch_key,run_id,item_id,stage,status,attempt) "
                    "VALUES (%s,%s,NULL,'blueprint','PENDING',1)",
                    (f'{run_id}:blueprint:attempt:1', run_id),
                )
            elif first_item_id:
                conn.execute(
                    "INSERT INTO exam_batch_outbox(dispatch_key,run_id,item_id,stage,status,attempt) "
                    "VALUES (%s,%s,%s,'item_generation','PENDING',1)",
                    (f'{run_id}:item:{first_item_id}:attempt:1', run_id, first_item_id),
                )
            self._enqueue_dispatch_job(conn, run_id, sid)
            state = deepcopy(raw_state)
            state['active_batch_run_id'] = run_id
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, fingerprint, {'run_id': run_id})
            run_row, items = self._load_run(conn, run_id)
            return project_batch_run(conn, run_row, items)

    def cancel_remaining(self, run_id: str, owner_id: str, key: str) -> dict:
        from .run_controls import cancel_run_remaining
        return cancel_run_remaining(self, run_id, owner_id, key)

    def retry_item(self, run_id: str, item_id: str, owner_id: str, key: str,
                   authorize_model: bool, *, extra_budget_tokens: int = 0) -> dict:
        from .run_controls import retry_run_item
        return retry_run_item(
            self, run_id, item_id, owner_id, key, authorize_model,
            extra_budget_tokens=extra_budget_tokens,
        )
