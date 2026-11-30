"""Version-bound AI review jobs; reviews never constitute customer approval."""
import copy
from uuid import uuid4
from .repository_base import now


class DraftReviewMixin:
    def admit_review(self, sid, version, key, base_content, base_scoring):
        command = 'draft-review:' + sid + ':' + key
        request_hash = self.hash([sid, version, base_content, base_scoring, 'review'])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior['job_id']
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                from services.workbench.repository import WorkbenchConflict
                raise WorkbenchConflict('会话已变化，请重新读取后检查')
            self._assert_idle(conn, row[2])
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            if (content_rev, scoring_rev) != (base_content, base_scoring):
                from services.workbench.repository import WorkbenchConflict
                raise WorkbenchConflict('内容或评分版本已变化')
            document = self._content(conn, sid, content_rev)
            scoring = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            from .review_context import review_context
            context = review_context(conn, sid, content_rev, scoring_rev)
            from .author_answer_spaces import answerability_scope
            scope = answerability_scope(document, spec)
            if scope:
                context['answerability'] = scope
            job_id = str(uuid4())
            job = {'job_id': job_id, 'exam_id': 'draft-first:' + job_id, 'target_exam_id': row[0],
                   'session_id': sid, 'job_kind': 'draft_review', 'status': 'QUEUED', 'stage': 'review',
                   'version': 1, 'created_at': now(), 'updated_at': now(), 'started_at': None,
                   'attempts': [], 'usage': {}, 'input': {'document': document, 'scoring': scoring, 'spec': spec, **context}}
            self._insert_job(conn, job)
            state = copy.deepcopy(row[2])
            state['task'] = {'id': job_id, 'status': 'QUEUED', 'stage': 'review'}
            state['draft_first'] = {**state.get('draft_first', {}), 'job_id': job_id, 'job_status': 'QUEUED'}
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, request_hash, {'job_id': job_id})
            return job_id

    def complete_review(self, job, report):
        sid = job['session_id']
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            _, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            request = job['input']
            if request['document']['revision'] != content_rev or (request.get('scoring') or {}).get('revision', 0) != scoring_rev:
                latest.update(status='COMPLETED', result={'status': 'STALE'}, stage='completed')
            else:
                import json
                from .answerability_repository import response_review_report
                report = response_review_report(request, report)
                conn.execute('INSERT INTO draft_first_reviews(review_id,session_id,content_revision,scoring_revision,'
                    'status,report) VALUES (%s,%s,%s,%s,%s,%s::jsonb)',
                    (job['job_id'], sid, content_rev, scoring_rev, report['status'], json.dumps(report)))
                latest.update(status='COMPLETED', result={'review_id': job['job_id'], 'status': report['status']},
                              stage='completed')
            self._set_job(conn, latest)
            self._publish_review(conn, sid, latest, content_rev, scoring_rev)

    def fail_review(self, job, status, error):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, job['session_id'])
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            latest.update(status=status, error=error, stage='reconciling' if status == 'RECONCILING' else 'failed')
            self._set_job(conn, latest)
            _, content_rev, scoring_rev = self._draft(conn, job['session_id'])
            self._publish_review(conn, job['session_id'], latest, content_rev, scoring_rev)

    def _publish_review(self, conn, sid, job, content_rev, scoring_rev):
        row = self._session(conn, sid, lock=True)
        state = copy.deepcopy(row[2])
        state['task'] = {'id': job['job_id'], 'status': job['status'], 'stage': job.get('stage')}
        state['draft_first'] = {**state.get('draft_first', {}), 'job_id': job['job_id'],
            'job_status': job['status'], 'content_revision': content_rev, 'scoring_revision': scoring_rev,
            'review': job.get('result')}
        self._save_state(conn, sid, state)
