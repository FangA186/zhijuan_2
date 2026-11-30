"""Shared PostgreSQL helpers for the draft-first aggregate."""
import copy
import json
from datetime import datetime, timezone
from services.api.repositories import PostgresJobRepository
from services.requirements.catalogue import digest
from services.workbench.repository import WorkbenchConflict


def now():
    return datetime.now(timezone.utc).isoformat()


class DraftRepositoryBase:
    def __init__(self, jobs=None):
        self.jobs = jobs or PostgresJobRepository()
        self.dsn, self.psycopg = self.jobs.dsn, self.jobs.psycopg

    def _lock(self, conn, sid):
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('draft-first:' + sid,))

    def _prior(self, conn, sid, command, request_hash):
        row = conn.execute('SELECT result FROM workbench_commands WHERE command_id=%s', (command,)).fetchone()
        if not row:
            return None
        if row[0].get('request_hash') != request_hash:
            raise WorkbenchConflict('幂等键已用于不同初稿请求')
        return row[0]

    def _command(self, conn, command, sid, version, request_hash, result):
        conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) "
                     "VALUES (%s,%s,%s,'APPLIED',%s::jsonb)",
                     (command, sid, version, json.dumps({**result, 'request_hash': request_hash})))

    def _session(self, conn, sid, *, lock=False):
        suffix = ' FOR UPDATE' if lock else ''
        row = conn.execute('SELECT exam_id,version,snapshot FROM workbench_sessions WHERE session_id=%s' + suffix,
                           (sid,)).fetchone()
        if not row:
            raise ValueError('工作会话不存在')
        return row

    def _assert_idle(self, conn, state):
        task_id = (state.get('task') or {}).get('id')
        if not task_id:
            return
        row = conn.execute("SELECT snapshot->>'status' FROM generation_jobs "
                           "WHERE snapshot->>'job_id'=%s", (task_id,)).fetchone()
        if row and row[0] in {'QUEUED', 'RUNNING', 'RECONCILING'}:
            raise WorkbenchConflict('当前任务尚未结束或结果待核对，请等待或核对后再操作')

    def _draft(self, conn, sid, *, lock=False):
        suffix = ' FOR UPDATE' if lock else ''
        row = conn.execute('SELECT spec,content_revision,scoring_revision FROM draft_first_sessions '
                           'WHERE session_id=%s' + suffix, (sid,)).fetchone()
        if not row:
            raise ValueError('当前会话尚未启用先初稿流程')
        from .layout_state import effective_spec
        return effective_spec(conn, sid, row[0]), row[1], row[2]

    def _save_state(self, conn, sid, state):
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() '
                     'WHERE session_id=%s', (json.dumps(state, ensure_ascii=False), sid))

    def _set_job(self, conn, job):
        job = copy.deepcopy(job)
        job['updated_at'] = now()
        conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s',
                     (json.dumps(job, ensure_ascii=False), job['exam_id']))
        return job

    def _insert_job(self, conn, job):
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)',
                     (job['exam_id'], json.dumps(job, ensure_ascii=False)))
        conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1')",
                     (job['job_id'],))

    def _invalidate(self, conn, sid):
        conn.execute("UPDATE draft_first_operations SET status='STALE',updated_at=now() "
                     "WHERE session_id=%s AND status='PROPOSED'", (sid,))
        conn.execute("UPDATE draft_first_confirmations SET status='SUPERSEDED',superseded_at=now() "
                     "WHERE session_id=%s AND status='CONFIRMED'", (sid,))
        conn.execute("UPDATE draft_first_artifacts SET status='STALE',updated_at=now() "
                     "WHERE session_id=%s AND status IN ('READY','QUEUED','BUILDING')", (sid,))

    @staticmethod
    def hash(value):
        return digest(value)
