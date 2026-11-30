"""Apply a post-draft scoring proposal without changing public paper content."""
import copy
import json
from services.workbench.repository import WorkbenchConflict
from .manual_scoring import apply_manual_scoring, unwrap_scoring_plan


class DraftScoringMixin:
    def apply_scoring(self, sid, version, operation_id, key, score_overrides=None):
        command = 'draft-scoring-apply:' + sid + ':' + key
        identity = [sid, version, operation_id, 'apply-scoring']
        if score_overrides is not None:
            identity.append(score_overrides)
        return self._apply_scoring_revision(sid, version, command, self.hash(identity),
                                            score_overrides or {}, operation_id=operation_id)

    def revise_scoring(self, sid, version, content_rev, scoring_rev, key, score_overrides):
        command = 'draft-scoring-apply:' + sid + ':' + key
        identity = [sid, version, content_rev, scoring_rev, 'revise-scoring', score_overrides]
        return self._apply_scoring_revision(sid, version, command, self.hash(identity),
                                            score_overrides, base_revisions=(content_rev, scoring_rev))

    def _apply_scoring_revision(self, sid, version, command, request_hash, score_overrides,
                                *, operation_id=None, base_revisions=None):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后应用评分')
            self._assert_idle(conn, row[2])
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            revisions = (content_rev, scoring_rev)
            document = self._content(conn, sid, content_rev)
            current = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            if operation_id is not None:
                basis = self._scoring_proposal(conn, sid, operation_id, revisions)
                created_by = 'scoring_proposal:' + operation_id
            else:
                if base_revisions != revisions:
                    raise WorkbenchConflict('内容或评分版本已变化，请刷新后重新调整')
                if current is None:
                    basis = self._manual_skeleton(document)
                    created_by = 'manual_scoring:0'
                else:
                    if current['content_revision'] != content_rev:
                        raise WorkbenchConflict('内容或评分版本已变化，请刷新后重新调整')
                    basis = current
                    created_by = 'manual_scoring:' + str(scoring_rev)
            source = self._manual_scoring_source(conn, sid, spec)
            plan = apply_manual_scoring(document, basis, current, score_overrides, source)
            conn.execute('INSERT INTO draft_first_scoring_revisions(session_id,revision,content_revision,plan,'
                'plan_hash,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s)',
                (sid, plan['revision'], content_rev, json.dumps(plan, ensure_ascii=False),
                 self.hash(plan), created_by))
            conn.execute('UPDATE draft_first_sessions SET scoring_revision=%s,updated_at=now() WHERE session_id=%s',
                         (plan['revision'], sid))
            self._invalidate(conn, sid)
            result = {'content_revision': content_rev, 'scoring_revision': plan['revision']}
            if operation_id is not None:
                conn.execute("UPDATE draft_first_operations SET status='COMPLETED',result=%s::jsonb,updated_at=now() "
                             "WHERE operation_id=%s", (json.dumps(result), operation_id))
            self._publish_scoring(conn, sid, row[2], document, plan['revision'], operation_id)
            self._command(conn, command, sid, version, request_hash, result)
            return result

    def _manual_skeleton(self, document):
        questions = [node for node in document.get('nodes', []) if node.get('kind') == 'question']
        return {
            'schema_version': 1,
            'revision': 1,
            'content_revision': document['revision'],
            'status': 'PROPOSED',
            'target_total_score_x100': None,
            'source_declared_total_score_x100': None,
            'items': [{
                'item_id': f"q:{node['node_id']}",
                'kind': 'question',
                'owner_node_ids': [node['node_id']],
                'points_x100': None,
                'contributes_to_maximum': True,
                'included_in_item_id': None,
                'source_evidence': [],
                'status': 'UNRESOLVED',
            } for node in questions],
        }

    def _scoring_proposal(self, conn, sid, operation_id, revisions):
        operation = conn.execute('SELECT intent,status,base_content_revision,base_scoring_revision,proposal '
            'FROM draft_first_operations WHERE operation_id=%s AND session_id=%s FOR UPDATE',
            (operation_id, sid)).fetchone()
        if not operation or operation[0] != 'SCORING' or operation[1] != 'PROPOSED':
            raise WorkbenchConflict('评分提案不存在、已应用或已过期')
        if operation[2:4] != revisions:
            raise WorkbenchConflict('内容或评分版本已变化，请重新生成评分提案')
        return unwrap_scoring_plan(operation[4])

    def _manual_scoring_source(self, conn, sid, spec):
        source_hash = spec.get('source_snapshot_id')
        if not source_hash:
            return {}
        row = conn.execute(
            "SELECT snapshot->'input'->'values'->'target_total_score_x100' "
            "FROM generation_jobs WHERE snapshot->>'session_id'=%s "
            "AND snapshot->>'job_kind'='draft_generation' "
            "AND snapshot->'input'->'spec'->>'source_snapshot_id'=%s "
            "AND snapshot->'input'->'spec'->>'requirements_revision'=%s "
            "AND (snapshot->>'status'='COMPLETED' OR snapshot ? 'recovered_content_revision') "
            "ORDER BY snapshot->>'created_at' DESC LIMIT 1",
            (sid, source_hash, str(spec.get('requirements_revision')))).fetchone()
        return {'target_total_score_x100': row[0]} if row else {}

    def _publish_scoring(self, conn, sid, old_state, document, scoring_rev, operation_id):
        state = copy.deepcopy(old_state)
        state['draft_first'] = {**state.get('draft_first', {}), 'content_revision': document['revision'],
            'status': document['status'],
            'scoring_revision': scoring_rev, 'operation_id': operation_id, 'operation_status': 'COMPLETED'}
        state['draft_first'].pop('confirmation_id', None)
        self._save_state(conn, sid, state)
