"""PostgreSQL persistence for Step-1 multi-paper list groups & draft form."""
from copy import deepcopy
from services.draft_first.repository_base import DraftRepositoryBase
from .auth import assert_owner
from .models import max_papers_limit
from .paper_list_models import resolve_group_payload
from .paper_list_storage import insert_group_row, resequence_positions, update_group_row

_COLS = (
    'group_id,owner_id,position,mode,paper_count,title,curriculum_selection,'
    'unit_node_ids,unit_summaries,reference_file,attachments,prompt_text,group_settings,updated_at'
)


def _row_dict(r) -> dict:
    return {
        'group_id': r[0], 'owner_id': r[1], 'position': r[2], 'mode': r[3],
        'paper_count': r[4], 'title': r[5],
        'curriculum_selection': deepcopy(r[6]),
        'unit_node_ids': list(r[7] or []),
        'unit_summaries': list(r[8] or []),
        'reference_file': deepcopy(r[9]),
        'attachments': list(r[10] or []),
        'prompt_text': r[11] or '',
        'group_settings': deepcopy(r[12] or {}),
        'updated_at': r[13].isoformat(),
    }


class PaperListRepository(DraftRepositoryBase):
    def _project(self, conn, sid: str, state: dict, *, owner_id: str | None = None) -> dict:
        rows = conn.execute(
            f'SELECT {_COLS} FROM exam_paper_list_groups WHERE source_session_id=%s ORDER BY position',
            (sid,),
        ).fetchall()
        if owner_id and rows:
            assert_owner(rows[0][1], owner_id)
        groups = [_row_dict(r) for r in rows]
        limit = max_papers_limit()
        total = sum(g['paper_count'] for g in groups)
        return {
            'session_id': sid,
            'max_papers': limit,
            'total_papers': total,
            'remaining_papers': max(0, limit - total),
            'groups': groups,
            'draft_form': deepcopy(state.get('paper_list_draft')),
        }

    def get_paper_list(self, sid: str, owner_id: str) -> dict:
        with self.psycopg.connect(self.dsn) as conn:
            _exam_id, _ver, state = self._session(conn, sid)
            return self._project(conn, sid, state, owner_id=owner_id)

    def add_group(self, sid: str, owner_id: str, raw: dict, key: str, *, curriculum=None) -> dict:
        data = resolve_group_payload(raw, curriculum=curriculum)
        reset_form = bool(raw.get('reset_form'))
        command = f'paper-list-add:{sid}:{key}'
        fingerprint = self.hash([sid, owner_id, data, reset_form])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, fingerprint)
            if prior and prior.get('group_id'):
                _eid, _v, state = self._session(conn, sid)
                plist = self._project(conn, sid, state, owner_id=owner_id)
                grp = next((g for g in plist['groups'] if g['group_id'] == prior['group_id']), None)
                return {'group': grp, 'paper_list': plist}
            _eid, ver, raw_state = self._session(conn, sid, lock=True)
            plist = self._project(conn, sid, raw_state, owner_id=owner_id)
            if data['paper_count'] > plist['remaining_papers']:
                raise ValueError(f'当前批次最多 {plist["max_papers"]} 张，还可加入 {plist["remaining_papers"]} 张')
            gid = insert_group_row(conn, sid, owner_id, len(plist['groups']), data)
            state = deepcopy(raw_state)
            state.pop('paper_list_draft', None)
            if reset_form:
                state['curriculum_selection'] = None
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, ver, fingerprint, {'group_id': gid})
            updated = self._project(conn, sid, state)
            grp = next(g for g in updated['groups'] if g['group_id'] == gid)
            return {'group': grp, 'paper_list': updated}

    def bulk_add_groups(self, sid: str, owner_id: str, raw_groups: list[dict], key: str, *, curriculum=None) -> dict:
        resolved = [resolve_group_payload(g, curriculum=curriculum) for g in raw_groups]
        needed = sum(g['paper_count'] for g in resolved)
        command = f'paper-list-bulk:{sid}:{key}'
        fingerprint = self.hash([sid, owner_id, resolved])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, fingerprint)
            if prior and prior.get('group_ids') is not None:
                _eid, _v, state = self._session(conn, sid)
                plist = self._project(conn, sid, state, owner_id=owner_id)
                gset = set(prior['group_ids'])
                return {'added_groups': [g for g in plist['groups'] if g['group_id'] in gset], 'paper_list': plist}
            _eid, ver, raw_state = self._session(conn, sid, lock=True)
            plist = self._project(conn, sid, raw_state, owner_id=owner_id)
            if needed > plist['remaining_papers']:
                raise ValueError(f'当前批次最多 {plist["max_papers"]} 张，还可加入 {plist["remaining_papers"]} 张')
            base_pos = len(plist['groups'])
            gids = [insert_group_row(conn, sid, owner_id, base_pos + i, item) for i, item in enumerate(resolved)]
            state = deepcopy(raw_state)
            state.pop('paper_list_draft', None)
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, ver, fingerprint, {'group_ids': gids})
            updated = self._project(conn, sid, state)
            gset = set(gids)
            return {'added_groups': [g for g in updated['groups'] if g['group_id'] in gset], 'paper_list': updated}

    def update_group(self, sid: str, owner_id: str, group_id: str, raw: dict, key: str, *, curriculum=None) -> dict:
        data = resolve_group_payload(raw, curriculum=curriculum)
        reset_form = bool(raw.get('reset_form'))
        command = f'paper-list-upd:{sid}:{group_id}:{key}'
        fingerprint = self.hash([sid, owner_id, group_id, data, reset_form])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, fingerprint)
            if prior:
                _eid, _v, state = self._session(conn, sid)
                plist = self._project(conn, sid, state, owner_id=owner_id)
                grp = next((g for g in plist['groups'] if g['group_id'] == group_id), None)
                return {'group': grp, 'paper_list': plist}
            _eid, ver, raw_state = self._session(conn, sid, lock=True)
            row = conn.execute(
                'SELECT owner_id, paper_count FROM exam_paper_list_groups WHERE source_session_id=%s AND group_id=%s FOR UPDATE',
                (sid, group_id),
            ).fetchone()
            if not row:
                raise ValueError('试卷分组不存在')
            assert_owner(row[0], owner_id)
            plist = self._project(conn, sid, raw_state)
            allowed = plist['remaining_papers'] + row[1]
            if data['paper_count'] > allowed:
                raise ValueError(f'当前批次最多 {plist["max_papers"]} 张，本组最多可设为 {allowed} 张')
            update_group_row(conn, group_id, data)
            next_state = deepcopy(raw_state)
            if reset_form:
                next_state['curriculum_selection'] = None
                self._save_state(conn, sid, next_state)
            self._command(conn, command, sid, ver, fingerprint, {'updated': True})
            updated = self._project(conn, sid, next_state)
            grp = next(g for g in updated['groups'] if g['group_id'] == group_id)
            return {'group': grp, 'paper_list': updated}

    def delete_group(self, sid: str, owner_id: str, group_id: str) -> dict:
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            _eid, _v, state = self._session(conn, sid, lock=True)
            row = conn.execute(
                f'SELECT {_COLS} FROM exam_paper_list_groups WHERE source_session_id=%s AND group_id=%s FOR UPDATE',
                (sid, group_id),
            ).fetchone()
            if not row:
                raise ValueError('试卷分组不存在')
            assert_owner(row[1], owner_id)
            removed = _row_dict(row)
            conn.execute('DELETE FROM exam_paper_list_groups WHERE group_id=%s', (group_id,))
            resequence_positions(conn, sid)
            return {'removed_group': removed, 'paper_list': self._project(conn, sid, state)}

    def save_draft(self, sid: str, owner_id: str, draft: dict | None) -> dict:
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            _eid, _v, raw_state = self._session(conn, sid, lock=True)
            plist = self._project(conn, sid, raw_state, owner_id=owner_id)
            state = deepcopy(raw_state)
            if draft:
                state['paper_list_draft'] = deepcopy(draft)
            else:
                state.pop('paper_list_draft', None)
            self._save_state(conn, sid, state)
            return {'draft_form': deepcopy(state.get('paper_list_draft')),
                    'paper_list': {**plist, 'draft_form': state.get('paper_list_draft')}}
