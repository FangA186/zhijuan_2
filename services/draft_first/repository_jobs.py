"""Mode upgrades and durable draft-generation admission/publication."""
import copy
from uuid import uuid4
from services.workbench.repository import WorkbenchConflict
from .repository_base import now


class DraftJobMixin:
    def enable(self, sid, version, key):
        command, request_hash = 'draft-mode:' + sid + ':' + key, self.hash([sid, version, 'enable'])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            if self._prior(conn, sid, command, request_hash):
                return
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后启用初稿流程')
            self._assert_idle(conn, row[2])
            existing = conn.execute('SELECT 1 FROM draft_first_sessions WHERE session_id=%s', (sid,)).fetchone()
            if existing:
                return
            task = (row[2].get('task') or {})
            if task.get('status') in {'QUEUED', 'RUNNING', 'RECONCILING'}:
                raise WorkbenchConflict('当前旧任务仍活动或待核对，不能自动升级')
            conn.execute('INSERT INTO draft_first_sessions(session_id,mode,spec,legacy_snapshot) '
                         'VALUES (%s,%s,%s::jsonb,%s::jsonb)', (sid, 'draft_first_v1', '{}',
                         __import__('json').dumps(row[2])))
            state = copy.deepcopy(row[2])
            from .guidance_values import restore_legacy_form
            restore_legacy_form(conn, sid, state)
            state['workflow_mode'] = 'draft_first_v1'
            state['draft_first'] = {'status': 'EMPTY', 'content_revision': 0, 'scoring_revision': 0}
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, request_hash, {'mode': 'draft_first_v1'})

    def admit_generation(self, sid, version, key, frozen, request_identity=None):
        command = 'draft-generation:' + sid + ':' + key
        request_hash = self.hash([sid, version, request_identity or frozen['input_hash']])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior['job_id']
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后生成初稿')
            self._assert_idle(conn, row[2])
            self._draft(conn, sid, lock=True)
            if frozen.get('setup_id'):
                from .setup_state import require_setup
                require_setup(conn,sid,row[2],frozen['setup_id'])
            current = row[2].get('draft_first') or {}
            if current.get('job_status') in {'QUEUED', 'RUNNING', 'RECONCILING'}:
                raise WorkbenchConflict('当前初稿任务尚未结束或待核对')
            from services.requirements.source_state import assert_source_state
            assert_source_state(conn, frozen)
            job_id = str(uuid4())
            job = {'job_id': job_id, 'exam_id': 'draft-first:' + job_id,
                   'target_exam_id': row[0], 'session_id': sid, 'job_kind': 'draft_generation',
                   'status': 'QUEUED', 'stage': 'draft_generation', 'version': 1,
                   'created_at': now(), 'updated_at': now(), 'started_at': None,
                   'input': frozen, 'attempts': [], 'usage': {}, 'request_hash': request_hash}
            self._insert_job(conn, job)
            state = copy.deepcopy(row[2])
            from .guidance_values import remember_form
            remember_form(state, frozen['spec'])
            if not frozen.get('setup_id'):
                from services.workbench.session_names import apply_paper_name
                apply_paper_name(state, frozen['spec'].get('title'))
            state['workflow_mode'] = 'draft_first_v1'
            state['draft_first'] = {'status': 'QUEUED', 'job_id': job_id, 'job_status': 'QUEUED',
                'content_revision': current.get('content_revision', 0),
                'scoring_revision': current.get('scoring_revision', 0)}
            if frozen.get('setup_id'):
                state['draft_setup']['generation_job_id']=job_id
                state['draft_setup']['generated_content_revision']=None
            state['task'] = {'id': job_id, 'status': 'QUEUED', 'stage': 'draft_generation'}
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, request_hash, {'job_id': job_id})
            return job_id

    def complete_generation(self, job, document, scoring_intent, *, drawings=()):
        from .validation import validate_paper
        sid = job['session_id']
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            if latest['status'] != 'RUNNING' or latest['version'] != job['version']:
                raise WorkbenchConflict('初稿任务已变化，迟到结果未应用')
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            revision = content_rev + 1
            document = validate_paper({**document, 'revision': revision})
            digest = self.hash(document)
            conn.execute('INSERT INTO draft_first_content_revisions(session_id,revision,document,content_hash,created_by) '
                         'VALUES (%s,%s,%s::jsonb,%s,%s)', (sid, revision,
                         __import__('json').dumps(document, ensure_ascii=False), digest, 'draft_author:' + job['job_id']))
            previous_header = (spec or {}).get('paper_header') or {}
            spec = {**copy.deepcopy(job['input']['spec']), 'scoring_intent': scoring_intent}
            if previous_header and not spec.get('paper_header'):
                spec['paper_header'] = copy.deepcopy(previous_header)
            conn.execute('UPDATE draft_first_sessions SET spec=%s::jsonb,content_revision=%s,binding_revision=0,layout_revision=0,updated_at=now() '
                         'WHERE session_id=%s', (__import__('json').dumps(spec, ensure_ascii=False), revision, sid))
            self._invalidate(conn, sid)
            latest.update(status='COMPLETED', stage='completed', result={'content_revision': revision,
                          'content_hash': digest, 'content_status': document['status']}, error=None)
            self._set_job(conn, latest)
            from .diagrams import save_drawings
            from services.template_search.storage import TemplateFileStore
            figures = save_drawings(sid, drawings, TemplateFileStore())
            self._publish_state(conn, sid, latest, revision, scoring_rev, document['status'], figures)
            return revision

    def finish_job(self, job, status, error):
        sid = job['session_id']
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            if latest.get('archived_by_session'):
                return
            latest.update(status=status, error=error, stage='reconciling' if status == 'RECONCILING' else 'failed')
            self._set_job(conn, latest)
            spec, content_rev, scoring_rev = self._draft(conn, sid)
            self._publish_state(conn, sid, latest, content_rev, scoring_rev, None)

    def _publish_state(self, conn, sid, job, content_rev, scoring_rev, content_status, figures=None):
        row = self._session(conn, sid, lock=True)
        state = copy.deepcopy(row[2])
        if figures:
            state['draft_diagram_assets'] = {**state.get('draft_diagram_assets', {}), **figures}
        if content_rev and state.get('draft_diagram_assets'):
            from .diagrams import current_figure_ids
            state['draft_current_figure_ids'] = current_figure_ids(self._content(conn, sid, content_rev))
        if job['status']=='COMPLETED' and (state.get('draft_setup') or {}).get('generation_job_id')==job['job_id']:
            state['draft_setup']['generated_content_revision']=content_rev
        state['draft_first'] = {'status': content_status or job['status'], 'job_id': job['job_id'],
            'job_status': job['status'], 'content_revision': content_rev, 'scoring_revision': scoring_rev,
            'error': job.get('error')}
        state['task'] = {'id': job['job_id'], 'status': job['status'], 'stage': job.get('stage')}
        self._save_state(conn, sid, state)
