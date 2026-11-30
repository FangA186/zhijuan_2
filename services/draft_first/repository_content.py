"""Transactional proposal application and append-only revision restore."""
import copy
import json
from services.workbench.repository import WorkbenchConflict


class DraftContentMixin:
    def apply_edit(self, sid, version, operation_id, key):
        command = 'draft-apply:' + sid + ':' + key
        request_hash = self.hash([sid, version, operation_id, 'apply'])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后应用修改')
            self._assert_idle(conn, row[2])
            _, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            operation = conn.execute('SELECT intent,status,base_content_revision,base_scoring_revision,proposal '
                'FROM draft_first_operations WHERE operation_id=%s AND session_id=%s FOR UPDATE',
                (operation_id, sid)).fetchone()
            if not operation or operation[0] != 'MODIFY' or operation[1] != 'PROPOSED':
                raise WorkbenchConflict('修改提案不存在、已应用或已过期')
            if (operation[2], operation[3]) != (content_rev, scoring_rev):
                conn.execute("UPDATE draft_first_operations SET status='STALE',updated_at=now() WHERE operation_id=%s",
                             (operation_id,))
                raise WorkbenchConflict('内容或评分版本已变化，请重新生成提案')
            document = self._content(conn, sid, content_rev)
            from .document import apply_proposal
            outcome = apply_proposal(document, operation[4])
            if 'diff' in operation[4] and operation[4]['diff'] != outcome['diff']:
                raise WorkbenchConflict('修改处理规则已变化，请重新生成并核对差异')
            updated = outcome['document']
            if updated['revision'] != content_rev + 1:
                raise ValueError('修改提案产生了错误的内容版本')
            conn.execute('INSERT INTO draft_first_content_revisions(session_id,revision,base_revision,document,'
                'content_hash,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s)',
                (sid, updated['revision'], content_rev, json.dumps(updated, ensure_ascii=False),
                 self.hash(updated), 'edit_proposal:' + operation_id))
            conn.execute('UPDATE draft_first_sessions SET content_revision=%s,updated_at=now() WHERE session_id=%s',
                         (updated['revision'], sid))
            from .formatting_scoring import scoring_after_format
            scoring = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            rebound = scoring_after_format(scoring, document, updated, outcome['diff'])
            if rebound:
                scoring_rev = rebound['revision']
                conn.execute('INSERT INTO draft_first_scoring_revisions(session_id,revision,content_revision,plan,'
                             'plan_hash,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s)',
                             (sid, scoring_rev, updated['revision'], json.dumps(rebound, ensure_ascii=False),
                              self.hash(rebound), 'format-rebind:' + operation_id))
                conn.execute('UPDATE draft_first_sessions SET scoring_revision=%s WHERE session_id=%s',
                             (scoring_rev, sid))
            self._invalidate(conn, sid)
            from .layout_rebind import rebind_after_content
            rebind_after_content(conn, sid, updated)
            result = {'content_revision': updated['revision'], 'diff': outcome['diff'], 'impact': outcome['impact']}
            conn.execute("UPDATE draft_first_operations SET status='COMPLETED',result=%s::jsonb,updated_at=now() "
                         "WHERE operation_id=%s", (json.dumps(result, ensure_ascii=False), operation_id))
            self._publish_revision(conn, sid, row[2], updated['revision'], scoring_rev, operation_id)
            self._command(conn, command, sid, version, request_hash, result)
            return result

    def restore(self, sid, version, revision, key):
        command = 'draft-restore:' + sid + ':' + key
        request_hash = self.hash([sid, version, revision, 'restore'])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后撤销')
            self._assert_idle(conn, row[2])
            _, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            history = [r[0] for r in conn.execute('SELECT document FROM draft_first_content_revisions '
                'WHERE session_id=%s ORDER BY revision', (sid,)).fetchall()]
            from .document import restore_revision
            restored = restore_revision(history, revision)
            updated = {**restored, 'revision': content_rev + 1}
            from .validation import validate_paper
            updated = validate_paper(updated)
            conn.execute('INSERT INTO draft_first_content_revisions(session_id,revision,base_revision,document,'
                'content_hash,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s)',
                (sid, updated['revision'], content_rev, json.dumps(updated, ensure_ascii=False),
                 self.hash(updated), 'restore:' + str(revision)))
            conn.execute('UPDATE draft_first_sessions SET content_revision=%s,updated_at=now() WHERE session_id=%s',
                         (updated['revision'], sid))
            self._invalidate(conn, sid)
            from .layout_rebind import rebind_after_content
            rebind_after_content(conn, sid, updated)
            result = {'content_revision': updated['revision'], 'restored_revision': revision}
            self._publish_revision(conn, sid, row[2], updated['revision'], scoring_rev, None)
            self._command(conn, command, sid, version, request_hash, result)
            return result

    def accept_partial(self, sid, version, content_revision, key):
        """Promote a teacher-reviewed PARTIAL draft to EDITABLE_DRAFT as a new revision."""
        command = 'draft-accept-partial:' + sid + ':' + key
        request_hash = self.hash([sid, version, content_revision, 'accept_partial'])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后再继续')
            self._assert_idle(conn, row[2])
            _, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            if content_rev != content_revision:
                raise WorkbenchConflict('初稿版本已变化，请刷新后再继续')
            document = self._content(conn, sid, content_rev)
            if document.get('status') == 'EDITABLE_DRAFT':
                result = {'content_revision': content_rev, 'already_editable': True}
                self._command(conn, command, sid, version, request_hash, result)
                return result
            from .validation import validate_paper
            updated = validate_paper({**copy.deepcopy(document), 'revision': content_rev + 1,
                                      'status': 'EDITABLE_DRAFT', 'completeness_issues': []})
            conn.execute('INSERT INTO draft_first_content_revisions(session_id,revision,base_revision,document,'
                'content_hash,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s)',
                (sid, updated['revision'], content_rev, json.dumps(updated, ensure_ascii=False),
                 self.hash(updated), 'teacher_accept_partial'))
            conn.execute('UPDATE draft_first_sessions SET content_revision=%s,updated_at=now() WHERE session_id=%s',
                         (updated['revision'], sid))
            self._invalidate(conn, sid)
            from .layout_rebind import rebind_after_content
            rebind_after_content(conn, sid, updated)
            result = {'content_revision': updated['revision']}
            self._publish_revision(conn, sid, row[2], updated['revision'], scoring_rev, None)
            self._command(conn, command, sid, version, request_hash, result)
            return result

    def _publish_revision(self, conn, sid, old_state, content_rev, scoring_rev, operation_id):
        state = copy.deepcopy(old_state)
        if state.get('draft_diagram_assets'):
            from .diagrams import current_figure_ids
            state['draft_current_figure_ids'] = current_figure_ids(self._content(conn, sid, content_rev))
        state['draft_first'] = {**state.get('draft_first', {}), 'status': 'EDITABLE_DRAFT',
            'content_revision': content_rev, 'scoring_revision': scoring_rev,
            'operation_id': operation_id, 'operation_status': 'COMPLETED', 'error': None}
        state['draft_first'].pop('confirmation_id', None)
        self._save_state(conn, sid, state)
