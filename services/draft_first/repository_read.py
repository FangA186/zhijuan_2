"""Public teacher projection; private model results never enter this read model."""
import copy
from .manual_scoring import project_scoring_limits, unwrap_scoring_plan
from .paper_delivery import ANSWER_SHEET_KINDS, PAPER_ONLY, delivery_mode


class DraftReadMixin:
    def paper(self, sid):
        with self.psycopg.connect(self.dsn) as conn:
            spec, content_rev, scoring_rev = self._draft(conn, sid)
            session_state = self._session(conn, sid)[2]
            from .setup_state import setup_projection
            setup=setup_projection(conn,sid,session_state)
            from .layout_override_store import public_layout_override
            layout_override = public_layout_override(session_state, content_rev, scoring_rev)
            from .layout_state import public_layout
            content = self._content(conn, sid, content_rev) if content_rev else None
            scoring = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            layout = public_layout(conn, sid, content_rev, content, spec, scoring)
            history = conn.execute('SELECT revision,base_revision,created_at FROM draft_first_content_revisions '
                                   'WHERE session_id=%s ORDER BY revision DESC', (sid,)).fetchall()
            operations = conn.execute('SELECT operation_id,intent,status,base_content_revision,'
                'base_scoring_revision,proposal,result,updated_at FROM draft_first_operations '
                'WHERE session_id=%s ORDER BY created_at DESC LIMIT 50', (sid,)).fetchall()
            source = self._manual_scoring_source(conn, sid, spec) if content and (
                scoring or any(row[1:3] == ('SCORING', 'PROPOSED') for row in operations)) else {}
            confirmations = conn.execute('SELECT confirmation_id,content_revision,scoring_revision,'
                'scoring_not_applicable,status,layout_version,created_at FROM draft_first_confirmations '
                'WHERE session_id=%s ORDER BY created_at DESC', (sid,)).fetchall()
            reviews = conn.execute('SELECT review_id,content_revision,scoring_revision,status,report,created_at '
                'FROM draft_first_reviews WHERE session_id=%s ORDER BY created_at DESC', (sid,)).fetchall()
            artifacts = conn.execute('SELECT artifact_id,kind,audience,status,content_revision,'
                'scoring_revision,confirmation_id,media_type,byte_length,sha256,error,binding_revision '
                'FROM draft_first_artifacts WHERE session_id=%s ORDER BY created_at DESC', (sid,)).fetchall()
        if delivery_mode(spec) == PAPER_ONLY:
            artifacts = [row for row in artifacts if row[1] not in ANSWER_SHEET_KINDS]
        from .question_styles import public_style_report
        return {'setup':setup,'question_style_report': public_style_report(content, spec.get('question_styles')), 'mode': 'draft_first_v1', 'spec': copy.deepcopy(spec), 'layout': layout,
                'layout_override': layout_override,
                'content': self._public_content(content),
                'scoring': self._public_scoring(scoring, content_rev, content, source),
                'render_manifest': self._manifest(content),
                'content_history': [{'revision': r[0], 'base_revision': r[1], 'created_at': r[2].isoformat()}
                                    for r in history],
                'operations': [self._public_operation(r, content, scoring_rev, source) for r in operations],
                'confirmations': [{'confirmation_id': r[0], 'content_revision': r[1],
                    'scoring_revision': r[2], 'scoring_not_applicable': r[3], 'status': r[4],
                    'layout_version': r[5], 'created_at': r[6].isoformat()} for r in confirmations],
                'reviews': [{'review_id': r[0], 'content_revision': r[1], 'scoring_revision': r[2],
                    'status': r[3], 'report': copy.deepcopy(r[4]), 'created_at': r[5].isoformat()} for r in reviews],
                'artifacts': [{'artifact_id': r[0], 'kind': r[1], 'audience': r[2], 'status': self._artifact_status(r, content_rev, scoring_rev, (layout.get('selected') or {}).get('binding_revision', 0)),
                    'content_revision': r[4], 'scoring_revision': r[5], 'confirmation_id': r[6],
                    'media_type': r[7], 'byte_length': r[8], 'sha256': r[9], 'error': r[10],
                    'download_url': f'/v1/workbench/sessions/{sid}/draft-artifacts/{r[0]}'
                        if self._artifact_status(r, content_rev, scoring_rev, (layout.get('selected') or {}).get('binding_revision', 0)) == 'READY' else None} for r in artifacts]}

    @staticmethod
    def _artifact_status(row, content_revision, scoring_revision, binding_revision=0):
        if row[3] == 'READY' and len(row) > 11 and (row[11] or 0) != binding_revision:
            return 'STALE'
        if row[3] == 'READY' and (row[4], row[5] or 0) != (content_revision, scoring_revision):
            return 'STALE'
        return row[3]

    def _content(self, conn, sid, revision):
        row = conn.execute('SELECT document FROM draft_first_content_revisions '
                           'WHERE session_id=%s AND revision=%s', (sid, revision)).fetchone()
        if not row:
            raise ValueError('初稿内容版本不存在')
        return row[0]

    def _scoring(self, conn, sid, revision):
        row = conn.execute('SELECT plan FROM draft_first_scoring_revisions '
                           'WHERE session_id=%s AND revision=%s', (sid, revision)).fetchone()
        if not row:
            raise ValueError('评分版本不存在')
        return row[0]

    @staticmethod
    def _public_content(document):
        if not document:
            return None
        allowed = {'schema_version', 'mode', 'revision', 'title', 'status', 'completeness_issues', 'nodes', 'format', 'listening'}
        return {key: copy.deepcopy(value) for key, value in document.items() if key in allowed}

    @staticmethod
    def _public_operation(row, content, scoring_rev, source):
        operation_id, intent, status, base_content, base_scoring, proposal, result, updated_at = row
        proposal = copy.deepcopy(proposal)
        if (content and intent == 'SCORING' and status == 'PROPOSED'
                and (base_content, base_scoring) == (content['revision'], scoring_rev)):
            plan = unwrap_scoring_plan(proposal)
            if limits := project_scoring_limits(content, plan, source):
                plan['manual_scoring'] = limits
        return {'operation_id': operation_id, 'intent': intent, 'status': status,
                'base_content_revision': base_content, 'base_scoring_revision': base_scoring,
                'proposal': proposal, 'result': copy.deepcopy(result), 'updated_at': updated_at.isoformat()}

    def _public_scoring(self, plan, current_content_revision, content=None, source=None):
        if not plan:
            return {'status': 'UNSPECIFIED', 'revision': 0, 'items': [],
                    'calculation': {'maximum_x100': None, 'bonus_x100': None, 'unknown_item_ids': []}}
        from .scoring import calculate_scores
        result = copy.deepcopy(plan)
        if plan.get('content_revision') != current_content_revision:
            result['status'] = 'STALE'
        result['calculation'] = calculate_scores(plan)
        if limits := project_scoring_limits(content, plan, source or {}):
            result['manual_scoring'] = limits
        return result

    @staticmethod
    def _manifest(document):
        if not document:
            return None
        from .docx_helpers import node_bookmark
        return {'content_revision': document['revision'], 'renderer': 'paper-standard-v1',
                'nodes': [{'node_id': node['node_id'],
                           'html': f'[data-node-id="{node["node_id"]}"]',
                           'docx_bookmark': node_bookmark(node['node_id']),
                           'page': None} for node in document['nodes']]}
