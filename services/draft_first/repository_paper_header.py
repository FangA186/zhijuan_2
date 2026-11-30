"""Explicit, versioned 命题人 selection; changes invalidate old student files."""
import copy
import json
from hashlib import sha256
from .repository_base import now
from .paper_header import normalize_author_selection, source_author
from services.workbench.repository import WorkbenchConflict


class DraftPaperHeaderMixin:
    def save_paper_header(self, sid, version, key, mode, name):
        clean = normalize_author_selection(mode, name)
        command = 'draft-paper-header:' + sid + ':' + key
        fingerprint = self.hash([sid, version, mode, clean])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            if self._prior(conn, sid, command, fingerprint):
                return
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请刷新后重新设置署名')
            self._assert_idle(conn, row[2])
            spec, content_rev, _ = self._draft(conn, sid, lock=True)
            if not content_rev or not spec:
                raise ValueError('请先生成内容初稿，再设置卷头署名')
            source_sha, source_text = self._author_source(spec) if mode == 'source' else (None, None)
            if mode == 'source' and not source_text:
                raise ValueError('原卷未识别到可沿用的命题人署名')
            selection = {'mode': mode, 'name': clean, 'source_sha256': source_sha,
                         'source_text': source_text, 'selected_at': now()}
            updated = copy.deepcopy(spec)
            header = copy.deepcopy(updated.get('paper_header') or {})
            header['author'] = selection
            header['revision'] = int(header.get('revision') or 0) + 1
            updated['paper_header'] = header
            conn.execute('UPDATE draft_first_sessions SET spec=%s::jsonb,updated_at=now() '
                         'WHERE session_id=%s', (json.dumps(updated, ensure_ascii=False), sid))
            self._invalidate(conn, sid)
            state = copy.deepcopy(row[2])
            state['draft_first'] = {**(state.get('draft_first') or {}), 'status': 'EDITABLE_DRAFT',
                                    'confirmation_id': None}
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, fingerprint,
                          {'paper_header': header, 'spec_revision': updated.get('revision')})

    def current_spec(self, sid):
        with self.psycopg.connect(self.dsn) as conn:
            spec, _, _ = self._draft(conn, sid)
        return spec or {}

    def _author_source(self, spec):
        from .input import _reference_docx
        template_id = (spec.get('content_outline') or {}).get('reference_template_id')
        if not template_id:
            return None, None
        docx, _ = _reference_docx({'template_id': template_id})
        if docx is None:
            return None, None
        return sha256(docx).hexdigest(), source_author(docx)
