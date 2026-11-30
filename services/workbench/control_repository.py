"""Versioned, audited local teacher control mutations; no model dispatch here."""
import copy
import hashlib
import json
from datetime import datetime, timezone

from .repository import WorkbenchRepository, WorkbenchConflict
from .control_policy import ACTIVE, controls, target_ids, owns


class ControlRepository:
    def __init__(self, repository=None):
        self.repo = repository or WorkbenchRepository()

    def jobs(self, conn, data, lock=False):
        rows = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=ANY(%s) "
            + ('FOR UPDATE' if lock else ''), (target_ids(data['state']),)).fetchall()
        return [r[0] for r in rows if owns(r[0], data['session_id'], data['exam_id'])]

    def projection(self, data):
        with self.repo.psycopg.connect(self.repo.dsn) as conn:
            return controls(data, self.jobs(conn, data))

    def mutate(self, session_id, version, key, action, payload):
        if not key or len(key) > 150: raise ValueError('需要有效的Idempotency-Key')
        digest = hashlib.sha256(json.dumps([session_id, version, action, payload],
            sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        with self.repo.psycopg.connect(self.repo.dsn) as conn, conn.transaction():
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('workbench:' + session_id,))
            prior = conn.execute("SELECT result->>'request_hash' FROM workbench_commands WHERE command_id=%s",
                ('control:' + key,)).fetchone()
            if prior:
                if prior[0] != digest: raise WorkbenchConflict('请求标识已用于不同控制操作')
                return
            row = conn.execute('SELECT exam_id,version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                (session_id,)).fetchone()
            if not row: raise FileNotFoundError('工作会话不存在')
            if row[1] != version: raise WorkbenchConflict('会话版本已变化，请重新读取后操作')
            data = {'session_id': session_id, 'exam_id': row[0], 'state': copy.deepcopy(row[2])}
            jobs = self.jobs(conn, data, True)
            policy = controls(data, jobs)
            if action == 'interrupt': self._interrupt(conn, data, jobs, policy)
            elif action == 'return-to-materials':
                from services.material_understanding.interruption import return_to_materials
                return_to_materials(data['state'], policy)
            elif action == 'archive-reconciling':
                from .reconciling_unlock import archive_reconciling
                archive_reconciling(conn, data['state'], jobs, policy)
            elif action == 'revise':
                from .input_revision import save_revision
                if not policy['can_edit']: raise WorkbenchConflict(policy['edit_reason'])
                save_revision(conn, data, payload, key)
            else: raise ValueError('未知控制操作')
            conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s',
                (json.dumps(data['state'], ensure_ascii=False), session_id))
            conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,"
                "before_snapshot,after_snapshot,result) VALUES (%s,%s,%s,'APPLIED',%s::jsonb,%s::jsonb,%s::jsonb)",
                ('control:' + key, session_id, version, json.dumps(row[2]),
                 json.dumps(data['state']), json.dumps({'action': action, 'request_hash': digest})))

    @staticmethod
    def _interrupt(conn, data, jobs, policy):
        if not policy['can_interrupt']: raise WorkbenchConflict(policy['interrupt_reason'])
        pending = False
        for job in jobs:
            if job.get('status') not in ACTIVE: continue
            old = job['version']
            status = 'CANCELLED' if job['status'] == 'QUEUED' or job['status'] == 'PAUSED' and not job.get('run_refs') else 'RECONCILING'
            pending |= status == 'RECONCILING'
            job.update(control_interrupt=True, stop_requested=True, status=status, version=old + 1,
                updated_at=datetime.now(timezone.utc).isoformat())
            conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE snapshot->>\'job_id\'=%s',
                (json.dumps(job), job['job_id']))
        state = data['state']
        state['interruption'] = {'requested_at': datetime.now(timezone.utc).isoformat(),
            'status': 'PENDING' if pending else 'STOPPED', 'job_ids': [j['job_id'] for j in jobs]}
        workflow = dict(state.get('workflow') or {})
        workflow.pop('authorization', None)
        workflow.update(stage='interrupted', summary='已请求中断，等待后台确认；已有内容和费用保留。' if pending
            else '任务已中断；原要求、文件及已完成内容保留。')
        state['workflow'] = workflow
        state['task'] = {**(state.get('task') or {}), 'status': 'RECONCILING' if pending else 'CANCELLED',
            'stage': 'reconciling' if pending else 'cancelled'}
