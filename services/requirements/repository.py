"""Durable job admission and session-bound proposal publication using existing tables."""
import copy
import json
from datetime import datetime, timezone
from uuid import uuid4
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository, WorkbenchConflict
from .catalogue import digest
from .input import session_epoch
from .budget import ExamTokenBudget


def now(): return datetime.now(timezone.utc).isoformat()


class RequirementsRepository:
    def __init__(self, jobs=None): self.jobs = jobs or PostgresJobRepository()
    def session(self, sid): return WorkbenchRepository(self.jobs).get(sid)

    def admit(self, sid, version, key, frozen, budget):
        request_hash = digest([sid, version, frozen['input_hash'], budget])
        command_id = 'requirements:' + sid + ':' + key
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn, conn.transaction():
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('workbench:' + sid,))
            prior = conn.execute('SELECT result FROM workbench_commands WHERE command_id=%s', (command_id,)).fetchone()
            if prior:
                if prior[0].get('request_hash') != request_hash: raise WorkbenchConflict('幂等键已用于不同理解请求')
                return prior[0]['job_id']
            row = conn.execute('SELECT exam_id,version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE', (sid,)).fetchone()
            if not row or row[1] != version: raise WorkbenchConflict('会话版本已变化，请重新读取')
            from .source_state import assert_source_state
            assert_source_state(conn, frozen)
            task_id = (row[2].get('task') or {}).get('id')
            active = conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_id'=%s AND snapshot->>'status' IN ('QUEUED','RUNNING','RECONCILING')", (task_id,)).fetchone()
            if active: raise WorkbenchConflict('当前任务尚未结束或待核对，不重复调用')
            if row[2].get('structure') != frozen['structure']: raise WorkbenchConflict('参考卷结构已变化')
            if budget is not None: ExamTokenBudget.configure(conn, row[0], budget)
            job_id = str(uuid4())
            job = {'job_id': job_id, 'exam_id': 'requirements:' + job_id, 'target_exam_id': row[0],
                   'session_id': sid, 'job_kind': 'requirements_interpretation', 'status': 'QUEUED',
                   'version': 1, 'created_at': now(), 'updated_at': now(), 'input': frozen,
                   'request_hash': request_hash, 'budget_enabled': budget is not None, 'chunks': [], 'attempts': [], 'repair_stalls': 0,
                   'result': None, 'usage': {}, 'stage': 'requirements'}
            conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)', (job['exam_id'], json.dumps(job)))
            conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1')", (job_id,))
            state = copy.deepcopy(row[2]); state.pop('requirements_confirmation', None)
            state['requirements_interpretation'] = {'job_id': job_id, 'status': 'QUEUED', 'input_hash': frozen['input_hash']}
            state['task'] = {'id': job_id, 'status': 'QUEUED', 'stage': 'requirements'}
            workflow = state.get('workflow') or {}; workflow.pop('authorization', None)
            workflow.update(stage='specification', summary='正在理解命题要求，尚未确认或开始出卷。')
            state['workflow'] = workflow
            conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s', (json.dumps(state), sid))
            conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES (%s,%s,%s,'APPLIED',%s::jsonb)",
                         (command_id, sid, version, json.dumps({'request_hash': request_hash, 'job_id': job_id})))
            return job_id

    def publish(self, job):
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn, conn.transaction():
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('workbench:' + job['session_id'],))
            row = conn.execute('SELECT snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE', (job['session_id'],)).fetchone()
            if not row or (row[0].get('requirements_interpretation') or {}).get('job_id') != job['job_id']:
                return False
            state = row[0]
            state['requirements_interpretation'] = {k: job.get(k) for k in ('job_id', 'status', 'result', 'error', 'repair_stalls')}
            state['requirements_interpretation']['input_hash'] = job['input']['input_hash']
            state['requirements_interpretation']['rounds'] = len(job['attempts'])
            state['task'] = {'id': job['job_id'], 'status': job['status'], 'stage': 'requirements'}
            conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s',
                         (json.dumps(state), job['session_id']))
            return True

    def current(self, job):
        session = self.session(job['session_id'])
        return bool(session and (session['state'].get('requirements_interpretation') or {}).get('job_id') == job['job_id']
                    and session_epoch(session) == job['input']['epoch'])
