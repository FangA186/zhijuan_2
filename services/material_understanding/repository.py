"""Durable, version-bound understanding admission and result application."""
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from services.draft_first.repository_base import DraftRepositoryBase, now
from services.workbench.repository import WorkbenchConflict, WorkbenchRepository
from .sources import epoch, matches_epoch


class UnderstandingRepository(DraftRepositoryBase):
    def admit(self, sid, version, key):
        if not key or len(key) > 200:
            raise ValueError('Idempotency-Key 必填且最多200字符')
        command = 'understanding:' + sid + ':' + key
        fingerprint = self.hash([sid, version])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, fingerprint)
            if prior:
                return prior['job_id']
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('材料已变化，请刷新后重新理解')
            self._assert_idle(conn, row[2])
            files = [r[0] for r in conn.execute('SELECT file FROM workbench_files WHERE session_id=%s ORDER BY created_at,file_id', (sid,))]
            messages = [r[0] for r in conn.execute('SELECT message FROM workbench_messages WHERE session_id=%s ORDER BY created_at,message_id', (sid,))]
            frozen = {'session_id': sid, 'state': row[2], 'files': files, 'messages': messages}
            if not files and not messages and not row[2].get('curriculum_selection'):
                raise ValueError('请先提供教材、材料或命题要求')
            jid, source_epoch = str(uuid4()), epoch(frozen)
            job = {'job_id': jid, 'exam_id': 'material-understanding:' + jid,
                   'job_kind': 'material_understanding', 'workbench_session_id': sid,
                   'version': 1, 'status': 'QUEUED', 'stage': 'understanding',
                   'created_at': now(), 'updated_at': now(), 'input_epoch': source_epoch,
                   'deadline_utc': (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat(),
                   'stop_requested': False, 'run_ids': [], 'usage_runs': [], 'activity': []}
            self._insert_job(conn, job)
            state = dict(row[2])
            if (state.get('workflow') or {}).get('stage') == 'interrupted':
                state['workflow'] = {**state['workflow'], 'stage': 'specification', 'summary': ''}
                state.pop('interruption', None)
            state['task'] = {'id': jid, 'kind': 'material_understanding', 'status': 'QUEUED', 'stage': 'understanding'}
            state['material_understanding'] = {'id': jid, 'status': 'QUEUED', 'input_epoch': source_epoch,
                                               'values': {}, 'field_issues': [], 'source_status': [], 'error': None}
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, fingerprint, {'job_id': jid})
            return jid

    def finish(self, job, status, payload=None, error=None, *, receipts=None):
        sid = job['workbench_session_id']
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            row = self._session(conn, sid, lock=True)
            current = WorkbenchRepository(self.jobs).get(sid)
            task = row[2].get('material_understanding') or {}
            actual = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE", (job['job_id'],)).fetchone()
            if actual and actual[0].get('status') == 'RECONCILING' and actual[0].get('control_interrupt'):
                if status != 'CANCELLED' or not actual[0].get('stop_requested'):
                    return False
                if receipts and [r['run_id'] for r in receipts] != actual[0].get('run_ids'):
                    return False
                stopped = dict(actual[0], status='CANCELLED', stage='cancelled', version=actual[0]['version'] + 1)
                if receipts:
                    stopped['interrupt_receipts'] = receipts
                elif job.get('usage_runs'):
                    stopped['usage_runs'] = job['usage_runs']
                self._set_job(conn, stopped)
                state = row[2]
                if task.get('id') == job['job_id'] and (state.get('task') or {}).get('id') == job['job_id']:
                    state['task'].update(status='CANCELLED', stage='cancelled')
                    state['material_understanding'].update(status='CANCELLED', error=None)
                    state['interruption'] = {**(state.get('interruption') or {}), 'status': 'STOPPED'}
                    self._save_state(conn, sid, state)
                return True
            if not actual or actual[0].get('status') != 'RUNNING':
                return False
            if actual[0].get('stop_requested'):
                status, payload, error = 'CANCELLED', None, 'MATERIAL_CANCELLED'
            job['version'] = actual[0]['version'] + 1
            if task.get('id') != job['job_id'] or not matches_epoch(current, job['input_epoch']):
                job.update(status='CANCELLED', stage='stale', error='材料已变化，旧理解结果未应用')
                self._set_job(conn, job)
                return False
            job['version'] = actual[0]['version'] + 1
            stage = 'done' if status == 'COMPLETED' else 'partial' if status == 'PARTIAL' else status.lower()
            job.update(status=status, stage=stage, error=error)
            if error in {'DSH_OFFICE_RESOURCES_UNAVAILABLE', 'DSH_PROVIDER_AUTH_FAILED', 'DSH_OUTPUT_TRUNCATED'}:
                job['error_code'] = error
            self._set_job(conn, job)
            state = dict(row[2])
            state['task'] = {'id': job['job_id'], 'kind': 'material_understanding', 'status': status, 'stage': job['stage']}
            visible_error = None
            if error:
                from services.public_errors.normalize import normalize_error
                from services.agent_runtime.failure_messages import failure_message
                visible_error = normalize_error(code=error, status=409 if status == 'RECONCILING' else 500,
                    message=('文档读取组件暂不可用，请联系维护人员检查配置。材料已保留。'
                             if error == 'DSH_OFFICE_RESOURCES_UNAVAILABLE' else
                             failure_message(error, '材料理解未完成，请查看记录后重试或替换文件。')), trace_id=job['job_id']).to_dict()['error']
            state['material_understanding'] = {**task, **(payload or {}), 'status': status, 'error': visible_error}
            self._save_state(conn, sid, state)
            return True

    def manual_continue(self, sid, version, key, *, ignored_file_ids=None):
        if not key or len(key) > 200:
            raise ValueError('Idempotency-Key 必填且最多200字符')
        ignored = sorted({str(item) for item in (ignored_file_ids or []) if item})
        command = 'understanding-manual:' + sid + ':' + key
        fingerprint = self.hash([sid, version, ignored])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, fingerprint)
            if prior:
                return prior
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('材料已变化，请刷新后重试')
            self._assert_idle(conn, row[2])
            files = [r[0] for r in conn.execute(
                'SELECT file FROM workbench_files WHERE session_id=%s ORDER BY created_at,file_id', (sid,))]
            messages = [r[0] for r in conn.execute(
                'SELECT message FROM workbench_messages WHERE session_id=%s ORDER BY created_at,message_id', (sid,))]
            ignored_set = set(ignored)
            owned = {f['id'] for f in files}
            if ignored_set - owned:
                raise ValueError('忽略的附件不属于当前会话')
            active_files = [f for f in files if f.get('kind') == 'original'
                            and f.get('status') == 'READY' and f['id'] not in ignored_set]
            has_textbooks = bool((row[2].get('curriculum_selection') or {}).get('textbooks'))
            has_messages = any(m.get('role') == 'user' and (m.get('text') or '').strip() for m in messages)
            has_paper_list = False
            if not (has_textbooks or active_files or has_messages):
                try:
                    has_paper_list = bool(conn.execute(
                        'SELECT 1 FROM exam_paper_list_groups WHERE source_session_id=%s LIMIT 1', (sid,),
                    ).fetchone())
                except Exception:
                    has_paper_list = False
            if not (has_textbooks or active_files or has_messages or has_paper_list):
                raise ValueError('请先选择教材、输入命题要求或保留至少一份可用材料')
            state = dict(row[2])
            prev_mu = dict(state.get('material_understanding') or {})
            ref_id = state.get('material_reference_id')
            if ref_id:
                ref_templates = [f for f in files if f.get('template_id') == ref_id
                                 and f.get('source_purpose') != 'supplementary']
                if ref_templates and all(f['id'] in ignored_set for f in ref_templates):
                    state.pop('material_reference_id', None)
                    state.pop('structure', None)
                    state.pop('mineru_outline', None)
            state['material_understanding'] = {
                'id': prev_mu.get('id'), 'status': 'MANUAL_OVERRIDE',
                'ignored_file_ids': ignored,
                'values': dict(prev_mu.get('values') or {}),
                'field_issues': list(prev_mu.get('field_issues') or []),
                'source_status': list(prev_mu.get('source_status') or []),
                'error': None,
            }
            state['material_understanding']['input_epoch'] = epoch(
                {'session_id': sid, 'state': state, 'files': files, 'messages': messages})
            if (state.get('workflow') or {}).get('stage') == 'interrupted':
                state['workflow'] = {**state['workflow'], 'stage': 'specification', 'summary': ''}
                state.pop('interruption', None)
            task_obj = state.get('task') or {}
            if task_obj.get('kind') == 'material_understanding' or (
                prev_mu.get('id') and task_obj.get('id') == prev_mu.get('id')
            ):
                state.pop('task', None)
            self._save_state(conn, sid, state)
            result = {'status': 'MANUAL_OVERRIDE', 'ignored_file_ids': ignored}
            self._command(conn, command, sid, version, fingerprint, result)
            return result
