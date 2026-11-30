"""ASK/MODIFY/SCORING operation admission and stale-safe model publication."""
import copy
import json
from services.workbench.repository import WorkbenchConflict
from .repository_base import now


class DraftOperationMixin:
    def admit_operation(self, sid, version, key, request):
        intent = request['intent']
        operation_id = request['operation_id']
        command = 'draft-operation:' + sid + ':' + key
        request_hash = self.hash([sid, version, request])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior['operation_id']
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后再操作')
            self._assert_idle(conn, row[2])
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            if (request['base_content_revision'], request['base_scoring_revision']) != (content_rev, scoring_rev):
                raise WorkbenchConflict('内容或评分版本已变化，请重新生成提案')
            document = self._content(conn, sid, content_rev)
            scoring = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            ids = {node['node_id'] for node in document['nodes']}
            if not set(request['target_node_ids']) <= ids:
                raise ValueError('选中元素已不存在，请刷新后重新选择')
            from .operation_scope import freeze_operation_scope
            request = freeze_operation_scope(request, document)
            available_files = {f['id'] for f in row[2].get('files', [])}
            if not set(request.get('referenced_file_ids', [])) <= available_files:
                raise ValueError('引用文件不属于当前会话')
            previous = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'session_id'=%s "
                "AND snapshot->>'job_kind'='draft_generation' AND snapshot->>'status'='COMPLETED' "
                "ORDER BY (snapshot->>'created_at')::timestamptz DESC LIMIT 1", (sid,)).fetchone()
            sources = (previous[0].get('input') if previous else {}).get('sources', [])
            prior_proposal = conn.execute('SELECT proposal FROM draft_first_operations WHERE session_id=%s '
                "AND intent=%s AND status='PROPOSED' AND base_content_revision=%s AND base_scoring_revision=%s "
                'ORDER BY created_at DESC LIMIT 1', (sid, intent, content_rev, scoring_rev)).fetchone()
            job = {'job_id': operation_id, 'exam_id': 'draft-first:' + operation_id,
                   'target_exam_id': row[0], 'session_id': sid, 'job_kind': 'draft_paper_operation',
                   'status': 'QUEUED', 'stage': intent.lower(), 'version': 1, 'created_at': now(),
                   'updated_at': now(), 'started_at': None, 'attempts': [], 'usage': {},
                   'input': {'request': request, 'document': document, 'scoring': scoring,
                             'spec': spec, 'sources': sources,
                             'previous_proposal': prior_proposal[0] if prior_proposal else None}}
            self._insert_job(conn, job)
            conn.execute('INSERT INTO draft_first_operations(operation_id,session_id,intent,status,'
                'base_content_revision,base_scoring_revision,request_hash) VALUES (%s,%s,%s,%s,%s,%s,%s)',
                (operation_id, sid, intent, 'QUEUED', content_rev, scoring_rev, request_hash))
            state = copy.deepcopy(row[2])
            state['task'] = {'id': operation_id, 'status': 'QUEUED', 'stage': intent.lower()}
            state['draft_first'] = {**state.get('draft_first', {}), 'job_id': operation_id,
                                    'job_status': 'QUEUED', 'operation_id': operation_id}
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, request_hash, {'operation_id': operation_id})
            return operation_id

    def complete_operation(self, job, payload):
        sid, operation_id = job['session_id'], job['job_id']
        intent = job['input']['request']['intent']
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            if latest['status'] != 'RUNNING' or latest['version'] != job['version']:
                raise WorkbenchConflict('操作任务已变化，迟到结果未应用')
            _, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            request = job['input']['request']
            stale = (content_rev != request['base_content_revision']
                     or scoring_rev != request['base_scoring_revision'])
            if intent == 'ASK':
                status, proposal, result = 'COMPLETED', None, payload
            else:
                status = 'STALE' if stale else 'PROPOSED'
                proposal, result = payload, None
            conn.execute('UPDATE draft_first_operations SET status=%s,proposal=%s::jsonb,result=%s::jsonb,'
                'updated_at=now() WHERE operation_id=%s', (status, json.dumps(proposal),
                json.dumps(result), operation_id))
            latest.update(status='COMPLETED', stage='completed',
                          result={'operation_status': status, 'operation_id': operation_id}, error=None)
            self._set_job(conn, latest)
            self._publish_operation(conn, sid, latest, content_rev, scoring_rev, status)

    def _publish_operation(self, conn, sid, job, content_rev, scoring_rev, operation_status):
        row = self._session(conn, sid, lock=True)
        state = copy.deepcopy(row[2])
        state['task'] = {'id': job['job_id'], 'status': job['status'], 'stage': job.get('stage')}
        state['draft_first'] = {**state.get('draft_first', {}), 'job_id': job['job_id'],
            'job_status': job['status'], 'operation_id': job['job_id'], 'operation_status': operation_status,
            'content_revision': content_rev, 'scoring_revision': scoring_rev, 'error': job.get('error')}
        self._save_state(conn, sid, state)

    def fail_operation(self, job, status, error):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, job['session_id'])
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            latest.update(status=status, error=error, stage='reconciling' if status == 'RECONCILING' else 'failed')
            self._set_job(conn, latest)
            conn.execute('UPDATE draft_first_operations SET status=%s,updated_at=now() WHERE operation_id=%s',
                         ('RECONCILING' if status == 'RECONCILING' else 'FAILED', job['job_id']))
            _, content_rev, scoring_rev = self._draft(conn, job['session_id'])
            self._publish_operation(conn, job['session_id'], latest, content_rev, scoring_rev, status)
