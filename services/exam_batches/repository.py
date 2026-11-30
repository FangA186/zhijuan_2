"""PostgreSQL persistence for editable phase-1 exam batch manifests."""
from copy import deepcopy
from uuid import uuid4
from services.draft_first.guidance_values import remember_form
from services.draft_first.input import prepare_draft_input
from services.draft_first.repository_base import DraftRepositoryBase, now
from services.draft_first.setup_state import database_epoch
from services.material_understanding.sources import epoch as mu_epoch
from services.requirements.source_state import assert_source_state
from services.workbench.repository import WorkbenchConflict
from services.workbench.session_names import apply_paper_name
from .auth import assert_owner
from .models import max_papers_limit
from .projection import project_manifest_response
from .storage import mark_manifest_cleared, persist_manifest
from .validation import validate_manifest_rows

_MANIFEST_COLS = (
    'manifest_id,owner_id,mode,status,manifest_revision,common_values,source_epoch,'
    'source_state,curriculum_selection_hash,template_ref,prefill_origin,manifest_hash,updated_at'
)


class BatchManifestRepository(DraftRepositoryBase):
    def has_active_manifest(self, sid: str) -> bool:
        try:
            with self.psycopg.connect(self.dsn) as conn:
                row = conn.execute(
                    "SELECT 1 FROM exam_batch_manifests WHERE source_session_id=%s AND status='ACTIVE'",
                    (sid,),
                ).fetchone()
                return bool(row)
        except Exception as exc:
            if getattr(exc, 'sqlstate', None) == '42P01':
                return False
            raise

    def _load_manifest_and_rows(self, conn, sid: str, *, lock: bool = False):
        suffix = ' FOR UPDATE' if lock else ''
        manifest = conn.execute(
            f'SELECT {_MANIFEST_COLS} FROM exam_batch_manifests WHERE source_session_id=%s{suffix}',
            (sid,),
        ).fetchone()
        if not manifest:
            return None, []
        rows = conn.execute(
            'SELECT row_id,position,title,variant_label,scope_node_ids,derived_selection,'
            'overrides,validation_issues,group_id,group_mode FROM exam_batch_manifest_rows '
            'WHERE manifest_id=%s ORDER BY position',
            (manifest[0],),
        ).fetchall()
        return manifest, rows

    def _load_session_bundle(self, conn, sid: str, state: dict, version: int) -> dict:
        files = [r[0] for r in conn.execute(
            'SELECT file FROM workbench_files WHERE session_id=%s ORDER BY created_at,file_id', (sid,),
        ).fetchall()]
        messages = [r[0] for r in conn.execute(
            'SELECT message FROM workbench_messages WHERE session_id=%s ORDER BY created_at,message_id', (sid,),
        ).fetchall()]
        return {'session_id': sid, 'version': version, 'state': state, 'files': files, 'messages': messages}

    def get_manifest(self, sid: str, owner_id: str) -> dict:
        with self.psycopg.connect(self.dsn) as conn:
            exam_id, version, state = self._session(conn, sid)
            manifest, row_records = self._load_manifest_and_rows(conn, sid)
            if manifest:
                assert_owner(manifest[1], owner_id)
            bundle = self._load_session_bundle(conn, sid, state, version)
            bundle['exam_id'] = exam_id
            return project_manifest_response(conn, sid, version, state, manifest, row_records, bundle)

    def save_manifest(self, sid: str, owner_id: str, version: int, expected_revision: int,
                      key: str, mode: str, common_values: dict, rows: list[dict],
                      *, curriculum=None) -> dict:
        limit = max_papers_limit()
        min_rows = 1 if mode == 'mixed_groups' else 2
        if not min_rows <= len(rows) <= limit:
            raise ValueError(f'多卷清单套数须在 {min_rows} 至 {limit} 套之间')
        command = f'batch-manifest:{sid}:{key}'
        fingerprint = self.hash([sid, owner_id, version, expected_revision, mode, common_values, rows])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, fingerprint)
            if prior:
                manifest, row_records = self._load_manifest_and_rows(conn, sid)
                exam_id, cur_ver, state = self._session(conn, sid)
                bundle = {**self._load_session_bundle(conn, sid, state, cur_ver), 'exam_id': exam_id}
                return project_manifest_response(conn, sid, cur_ver, state, manifest, row_records, bundle)
            exam_id, cur_ver, raw_state = self._session(conn, sid, lock=True)
            if cur_ver != version:
                raise WorkbenchConflict('会话已变化，请刷新后再保存多卷清单')
            self._assert_idle(conn, raw_state)
            self._draft(conn, sid)
            existing, existing_rows = self._load_manifest_and_rows(conn, sid, lock=True)
            if existing:
                assert_owner(existing[1], owner_id)
                if existing[3] == 'ACTIVE' and existing[4] != expected_revision:
                    raise WorkbenchConflict('多卷清单版本已变化，请刷新后重试')
                if existing[3] == 'CLEARED' and expected_revision not in (0, existing[4]):
                    raise WorkbenchConflict('多卷清单版本已变化，请刷新后重试')
                manifest_id, next_revision = existing[0], existing[4] + 1
            else:
                if expected_revision != 0:
                    raise WorkbenchConflict('多卷清单尚未创建或版本不匹配，请刷新后重试')
                manifest_id, next_revision = f'bm_{uuid4().hex[:16]}', 1
            bundle = {**self._load_session_bundle(conn, sid, raw_state, cur_ver), 'exam_id': exam_id}
            prep_bundle, prep_values = bundle, {**common_values, 'question_styles': {'mode': 'exclusive', 'items': []}}
            fb_sel = next((r.get('curriculum_selection') for r in rows if isinstance(r.get('curriculum_selection'), dict) and r['curriculum_selection'].get('textbooks')), None)
            if not raw_state.get('curriculum_selection') and fb_sel:
                prep_values.setdefault('material_id', fb_sel['textbooks'][0]['material_id'])
                prep_values.setdefault('curriculum_selection_hash', fb_sel['selection_hash'])
                prep_values.setdefault('taught_scope', {'topics': list(fb_sel.get('allowed_leaf_ids') or ['custom'])})
            if mode == 'mixed_groups' and not raw_state.get('material_understanding') and not raw_state.get('structure'):
                mu_st = {**raw_state}
                if not mu_st.get('curriculum_selection') and fb_sel:
                    mu_st['curriculum_selection'] = fb_sel
                tmp = {**bundle, 'state': mu_st}
                mu_st['material_understanding'] = {
                    'id': None, 'status': 'MANUAL_OVERRIDE', 'ignored_file_ids': [],
                    'values': {}, 'field_issues': [], 'source_status': [], 'error': None,
                    'input_epoch': mu_epoch(tmp),
                }
                prep_bundle = {**bundle, 'state': mu_st}
            frozen = prepare_draft_input(prep_bundle, prep_values, curriculum=curriculum)
            assert_source_state(conn, frozen)
            saved_values = {k: deepcopy(v) for k, v in frozen['values'].items() if k != 'question_styles'}
            state = deepcopy(raw_state)
            apply_paper_name(state, saved_values.get('title'))
            source_epoch = database_epoch(conn, sid, state, saved_values)
            previous = state.get('draft_setup') or {}
            if not (previous.get('values') == saved_values and previous.get('source_epoch') == source_epoch
                    and previous.get('source_state') == frozen['source_state']):
                state['draft_setup'] = {
                    'setup_id': str(uuid4()), 'values': saved_values, 'saved_at': now(),
                    'source_epoch': source_epoch, 'source_state': deepcopy(frozen['source_state']),
                    'style_decision': 'unrestricted', 'accepted_styles': {'mode': 'exclusive', 'items': []},
                    'advice': None, 'generation_job_id': None, 'generated_content_revision': None,
                }
            remember_form(state, saved_values)
            existing_row_ids = {r[0] for r in existing_rows}
            evaluated, _ = validate_manifest_rows(
                mode, saved_values, rows, state.get('curriculum_selection'), bundle, curriculum=curriculum,
            )
            persisted_rows = []
            for item in evaluated:
                rid = item['row_id'] if item['row_id'] in existing_row_ids else f'bmr_{uuid4().hex[:16]}'
                persisted_rows.append({**item, 'row_id': rid})
            sel = state.get('curriculum_selection') or {}
            tpl_id = (frozen.get('structure') or {}).get('template_id') or state.get('material_reference_id')
            tpl_ref = {'template_id': tpl_id} if tpl_id else None
            manifest_hash = self.hash([mode, saved_values, source_epoch, persisted_rows])
            persist_manifest(
                conn,
                manifest_id=manifest_id, sid=sid, owner_id=owner_id, mode=mode,
                next_revision=next_revision, saved_values=saved_values, source_epoch=source_epoch,
                source_state=frozen['source_state'], selection_hash=sel.get('selection_hash'),
                template_ref=tpl_ref, manifest_hash=manifest_hash, persisted_rows=persisted_rows,
            )
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, fingerprint, {'saved': True, 'manifest_revision': next_revision})
            manifest, row_records = self._load_manifest_and_rows(conn, sid)
            bundle = {**self._load_session_bundle(conn, sid, state, cur_ver + 1), 'exam_id': exam_id}
            return project_manifest_response(conn, sid, cur_ver + 1, state, manifest, row_records, bundle)

    def clear_manifest(self, sid: str, owner_id: str, version: int, expected_revision: int, key: str) -> dict:
        command = f'batch-manifest-clear:{sid}:{key}'
        fingerprint = self.hash([sid, owner_id, version, expected_revision, 'CLEAR'])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, fingerprint)
            if prior:
                exam_id, cur_ver, state = self._session(conn, sid)
                bundle = {**self._load_session_bundle(conn, sid, state, cur_ver), 'exam_id': exam_id}
                return project_manifest_response(conn, sid, cur_ver, state, None, [], bundle)
            exam_id, cur_ver, raw_state = self._session(conn, sid, lock=True)
            if cur_ver != version:
                raise WorkbenchConflict('会话已变化，请刷新后再退回单卷')
            self._assert_idle(conn, raw_state)
            existing, _ = self._load_manifest_and_rows(conn, sid, lock=True)
            if existing:
                assert_owner(existing[1], owner_id)
                if existing[3] == 'ACTIVE' and existing[4] != expected_revision:
                    raise WorkbenchConflict('多卷清单版本已变化，请刷新后重试')
                if existing[3] == 'CLEARED' and expected_revision not in (0, existing[4]):
                    raise WorkbenchConflict('多卷清单版本已变化，请刷新后重试')
                if existing[3] == 'ACTIVE':
                    mark_manifest_cleared(conn, existing[0])
            state = deepcopy(raw_state)
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, fingerprint, {'cleared': True})
            bundle = {**self._load_session_bundle(conn, sid, state, cur_ver + 1), 'exam_id': exam_id}
            return project_manifest_response(conn, sid, cur_ver + 1, state, None, [], bundle)
