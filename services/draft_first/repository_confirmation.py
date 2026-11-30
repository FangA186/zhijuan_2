"""Customer confirmation bound to exact content, scoring and AI review snapshots."""
import copy
import json
from uuid import uuid4
from services.workbench.repository import WorkbenchConflict
from .layout_profile import layout_version as _layout_version


class DraftConfirmationMixin:
    def confirm(self, sid, version, key, request):
        command = 'draft-confirm:' + sid + ':' + key
        request_hash = self.hash([sid, version, request])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后定稿')
            self._assert_idle(conn, row[2])
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            if (request['content_revision'], request['base_scoring_revision']) != (content_rev, scoring_rev):
                raise WorkbenchConflict('内容或评分版本已变化，请重新核对')
            from .layout_state import selected_layout
            layout = selected_layout(conn, sid)
            if layout and layout.get('compiled') and layout['content_revision'] != content_rev:
                raise WorkbenchConflict('内容已变化，需重新检查版式后定稿')
            from .pdf_layout_binding import require_pdf_previews
            require_pdf_previews(conn,sid,layout,content_rev,scoring_rev,(row[2].get('structure') or row[2].get('mineru_outline')))
            content = self._content(conn, sid, content_rev)
            from .answerability_repository import require_answerability
            require_answerability(conn, sid, content, spec)
            if content['status'] != 'EDITABLE_DRAFT':
                raise ValueError('初稿仍不完整，不能作为完整定稿')
            not_applicable = request['scoring_not_applicable'] is True
            scoring = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            if (spec.get('layout_preferences') or {}).get('source') == 'reference_major_layout_v1':
                from services.template_search.storage import TemplateFileStore
                from .canonical_student_word import DOCX_MEDIA, PDF_MEDIA, current_candidate, read_candidate_asset
                store = TemplateFileStore()
                files = current_candidate(layout, content, spec, None if not_applicable else scoring, store)
                for media in (DOCX_MEDIA, PDF_MEDIA):
                    read_candidate_asset(files, media, store)
            if not_applicable:
                confirmed_scoring_rev = self._confirm_unscored(conn, sid, content, scoring_rev)
            else:
                confirmed_scoring_rev = self._confirm_scoring(conn, sid, content, scoring, request['dispositions'])
            reviews = conn.execute('SELECT review_id,status,report FROM draft_first_reviews '
                'WHERE session_id=%s AND content_revision=%s AND scoring_revision=%s ORDER BY created_at DESC LIMIT 1',
                (sid, content_rev, scoring_rev)).fetchall()
            self._check_dispositions(reviews, request['dispositions'])
            if confirmed_scoring_rev != scoring_rev:
                self._invalidate(conn, sid)
            from .layout_state import selected_layout
            from .paper_delivery import assert_combined_layout
            assert_combined_layout(spec, selected_layout(conn, sid))
            confirmation_id = str(uuid4())
            snapshot = [{'review_id': r[0], 'status': r[1], 'report': copy.deepcopy(r[2])} for r in reviews]
            conn.execute("UPDATE draft_first_confirmations SET status='SUPERSEDED',superseded_at=now() "
                         "WHERE session_id=%s AND status='CONFIRMED'", (sid,))
            conn.execute('INSERT INTO draft_first_confirmations(confirmation_id,session_id,content_revision,'
                'scoring_revision,scoring_not_applicable,requirements_revision,layout_version,review_snapshot,'
                'dispositions,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s)',
                (confirmation_id, sid, content_rev, confirmed_scoring_rev or None, not_applicable,
                 spec.get('requirements_revision', 1), _layout_version(spec.get("layout_preferences")),
                 json.dumps(snapshot, ensure_ascii=False), json.dumps(request['dispositions'], ensure_ascii=False),
                 'CONFIRMED'))
            if confirmed_scoring_rev:
                conn.execute('UPDATE draft_first_sessions SET scoring_revision=%s,updated_at=now() WHERE session_id=%s',
                             (confirmed_scoring_rev, sid))
            state = copy.deepcopy(row[2])
            state['draft_first'] = {**state.get('draft_first', {}), 'status': 'CONFIRMED',
                'content_revision': content_rev, 'scoring_revision': confirmed_scoring_rev,
                'confirmation_id': confirmation_id}
            self._save_state(conn, sid, state)
            result = {'confirmation_id': confirmation_id, 'content_revision': content_rev,
                      'scoring_revision': confirmed_scoring_rev}
            self._command(conn, command, sid, version, request_hash, result)
            return result

    def _confirm_unscored(self, conn, sid, content, previous_revision):
        from .scoring import validate_scoring_plan
        plan = {'schema_version': 1, 'revision': previous_revision + 1,
                'content_revision': content['revision'], 'status': 'NOT_APPLICABLE',
                'target_total_score_x100': None, 'source_declared_total_score_x100': None, 'items': []}
        validate_scoring_plan(plan, content)
        conn.execute('INSERT INTO draft_first_scoring_revisions(session_id,revision,content_revision,plan,'
                     'plan_hash,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s)',
                     (sid, plan['revision'], content['revision'], json.dumps(plan, ensure_ascii=False),
                      self.hash(plan), 'customer_unscored_confirmation'))
        return plan['revision']

    def _confirm_scoring(self, conn, sid, content, scoring, dispositions):
        if not scoring or scoring.get('content_revision') != content['revision']:
            raise ValueError('普通定稿需要先应用当前内容的评分方案，或明确选择无分值练习卷')
        from .scoring import calculate_scores
        totals = calculate_scores(scoring)
        if totals['unknown_item_ids'] or totals['maximum_x100'] is None:
            raise ValueError('评分仍有未定项；可继续编辑、下载初稿或明确选择无分值练习卷')
        difference = totals.get('target_difference_x100')
        if difference and not any(d.get('kind') == 'SCORE_DIFFERENCE' and d.get('reason', '').strip()
                                  for d in dispositions):
            raise ValueError('声明总分与计算合计不同，请调整或记录客户接受差异的原因')
        plan = {**copy.deepcopy(scoring), 'revision': scoring['revision'] + 1, 'status': 'CUSTOMER_CONFIRMED'}
        from .scoring import validate_scoring_plan
        validate_scoring_plan(plan, content)
        conn.execute('INSERT INTO draft_first_scoring_revisions(session_id,revision,content_revision,plan,'
            'plan_hash,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s)',
            (sid, plan['revision'], content['revision'], json.dumps(plan, ensure_ascii=False),
             self.hash(plan), 'customer_confirmation'))
        return plan['revision']

    @staticmethod
    def _check_dispositions(reviews, dispositions):
        unresolved = [(r[0], issue.get('issue_id')) for r in reviews if r[1] in {'FAIL', 'REVIEW'}
                      for issue in (r[2].get('issues') or []) if issue.get('severity') != 'INFO']
        handled = {(d.get('review_id'), d.get('issue_id')) for d in dispositions
                   if d.get('reason', '').strip() and d.get('action') in {'ACCEPTED', 'RESOLVED'}}
        if any(item not in handled for item in unresolved):
            raise ValueError('仍有AI检查建议未处置；请修改或记录“已知悉并接受”的原因')
