"""Durable layout preparation and explicit append-only adoption, preserving content."""
import copy
import json
from uuid import uuid4
from services.workbench.repository import WorkbenchConflict
from .repository_base import now


class DraftLayoutMixin:
    def admit_layout(self, sid, version, key, previous_job_id=None, *, allow_content_rebind=False,
                     authorize_model=False, output_format='word_pdf', scoring_not_applicable=False):
        if output_format not in {'word', 'word_pdf'}:
            raise ValueError('版式任务格式无效')
        command = 'draft-layout:' + sid + ':' + key
        request_args = [sid, version, previous_job_id, allow_content_rebind, authorize_model, output_format]
        if scoring_not_applicable:
            request_args.append(True)
        request_hash = self.hash(request_args)
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior['job_id']
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请刷新后读取版式')
            self._assert_idle(conn, row[2])
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            if not content_rev:
                raise ValueError('请先生成内容初稿')
            from .input import _reference_docx
            from .layout_source import layout_structure, validate_layout_source
            structure = layout_structure(row[2], spec)
            source, refs = _reference_docx(structure)
            if source is None:
                reasons = {'UNSUPPORTED': '当前来源不支持原生Word版式；可明确改用标准排版',
                           'READ_FAILED': '原Word读取失败，请恢复来源文件后重试',
                           'UNKNOWN': '尚未确定可用的原Word来源；内容编辑和标准预览仍可继续'}
                raise ValueError(reasons[(refs or {}).get('read_status', 'UNKNOWN')])
            validate_layout_source(structure, spec, refs)
            from services.template_search.storage import TemplateFileStore
            from .layout_profile import build_layout_preferences
            stored = TemplateFileStore().save('draft-layout-' + sid, 'reference.docx', source)
            preferences = build_layout_preferences(structure, docx_bytes=source, source_refs=refs)
            content = self._content(conn, sid, content_rev)
            from .document_format_origin import explicit_document_format
            teacher_format = explicit_document_format(conn, sid, content)
            from .layout_review_history import assert_fresh_admission, inherited_history
            # Word-only jobs spend no review rounds, so prior AI reviews must not block them.
            if not previous_job_id and output_format != 'word' and authorize_model:
                assert_fresh_admission(conn, sid, content, stored['sha256'])
            assets = {f['id']: {'storage_key': f.get('storage_key'), 'sha256': f.get('sha256')}
                      for f in row[2].get('files', []) if f.get('storage_key')}
            assets.update(row[2].get('draft_diagram_assets', {}))
            job_id = str(uuid4())
            job = {'job_id': job_id, 'exam_id': 'draft-layout:' + job_id, 'session_id': sid,
                'job_kind': 'draft_layout', 'status': 'QUEUED', 'stage': 'layout', 'version': 1,
                'created_at': now(), 'updated_at': now(), 'started_at': None, 'attempts': [], 'usage': {},
                'input': {'content': content, 'spec': spec, 'assets': assets, 'source': stored,
                          'preferences': preferences, 'format': output_format,
                          'teacher_document_format': teacher_format,
                          'scoring': self._scoring(conn, sid, scoring_rev) if scoring_rev else None}}
            if output_format == 'word_pdf':
                job['input'].update(canonical_student_word=True, skip_visual_review=authorize_model is not True)
                if scoring_not_applicable:
                    job['input']['scoring_not_applicable'] = True
            if previous_job_id:
                previous_row = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s',
                    ('draft-layout:' + previous_job_id,)).fetchone()
                previous = previous_row[0] if previous_row else {}
                if previous.get('session_id') != sid:
                    raise ValueError('只能刷新本会话已确定结果的版式预览')
                if previous['input']['source']['sha256'] != stored['sha256']:
                    raise WorkbenchConflict('参考 Word 已变化，请准备当前来源的预览')
                job['input']['rebuilt_from'] = previous_job_id
                if output_format == 'word':
                    self._insert_job(conn, job)
                    self._mark_task(conn, sid, version, job_id)
                    self._command(conn, command, sid, version, request_hash, {'job_id': job_id})
                    return job_id
                from .layout_continuation import rebuild_binding
                from .layout_review_history import assert_latest_review
                assert_latest_review(conn, sid, previous)
                budget = rebuild_binding(previous, authorize_model)
                job.update(inherited_history(previous))
                job['review_issues'] = []  # Findings refer to old candidate bytes only.
                job['repair_rounds'] = budget['repair_rounds']
                job['repair_limit'] = budget['repair_limit']
                job['input']['skip_visual_review'] = budget['skip_visual_review']
            self._insert_job(conn, job)
            self._mark_task(conn, sid, version, job_id)
            self._command(conn, command, sid, version, request_hash, {'job_id': job_id})
            return job_id

    def _mark_task(self, conn, sid, version, job_id):
        row = self._session(conn, sid, lock=True)
        state = copy.deepcopy(row[2])
        state['draft_layout_job_id'] = job_id
        state['task'] = {'id': job_id, 'status': 'QUEUED', 'kind': 'draft_layout'}
        self._save_state(conn, sid, state)

    def adopt_layout(self, sid, version, key, job_id):
        command = 'draft-layout-adopt:' + sid + ':' + key
        request_hash = self.hash([sid, version, job_id])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            if self._prior(conn, sid, command, request_hash):
                return
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请刷新后采用版式')
            self._assert_idle(conn, row[2])
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            job_row = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s', ('draft-layout:' + job_id,)).fetchone()
            job = job_row[0] if job_row else {}
            from .layout_adoption_guard import preview_ready_for_teacher
            from .layout_review_history import assert_latest_review
            if job.get('session_id') != sid or not preview_ready_for_teacher(job):
                raise ValueError('当前版式预览尚不能采用，请检查文件或刷新预览')
            assert_latest_review(conn, sid, job)
            compiled = job['result']['compiled']
            if compiled['content_revision'] != content_rev or job['input']['content'] != self._content(conn, sid, content_rev):
                raise WorkbenchConflict('内容已变化，旧版式候选需重新检查')
            from services.template_search.storage import TemplateFileStore
            from .layout_adoption_guard import assert_canonical_candidate
            store = TemplateFileStore()
            scoring = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            student_files = assert_canonical_candidate(job, spec, scoring, store)
            old = conn.execute('SELECT layout_revision,binding_revision FROM draft_first_sessions WHERE session_id=%s', (sid,)).fetchone()
            layout_rev, binding_rev = old[0] + 1, old[1] + 1
            mapping = {'prepared_from_job_id': job_id, 'compiled': compiled, 'preferences': job['input']['preferences'],
                       'source': job['input']['source'], 'student_files': student_files,
                       'scoring_not_applicable': bool(job['input'].get('scoring_not_applicable'))}
            hashes = {'source_sha256': job['input']['source']['sha256'],
                      'layout_hash': mapping['preferences']['layout_profile']['layout_hash']}
            conn.execute('INSERT INTO draft_first_layout_bindings(session_id,revision,layout_revision,content_revision,'
                'structure_version,template_hashes,strategy,mapping,check_result,render_assets,binding_hash) '
                'VALUES (%s,%s,%s,%s,1,%s::jsonb,%s,%s::jsonb,%s,%s::jsonb,%s)',
                (sid, binding_rev, layout_rev, content_rev, json.dumps(hashes), 'reference_major_layout_v1',
                 json.dumps(mapping, ensure_ascii=False), 'PASS', json.dumps(job['result']['previews']), compiled['binding_hash']))
            conn.execute('UPDATE draft_first_sessions SET layout_revision=%s,binding_revision=%s WHERE session_id=%s',
                         (layout_rev, binding_rev, sid))
            self._invalidate(conn, sid)
            state = copy.deepcopy(row[2])
            state['draft_first'] = {**state.get('draft_first', {}), 'status': 'EDITABLE_DRAFT', 'confirmation_id': None}
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, request_hash, {'layout_revision': layout_rev, 'binding_revision': binding_rev})

    def finish_layout(self, job, status, error, result=None):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, job['session_id'])
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            if latest['status'] != 'RUNNING' or latest['version'] != job['version']:
                raise WorkbenchConflict('版式任务已变化；迟到结果未应用')
            latest.update(status=status, stage='completed' if status == 'COMPLETED' else status.lower(),
                          error=error, result=result)
            self._set_job(conn, latest)
            row = self._session(conn, job['session_id'], lock=True)
            state = copy.deepcopy(row[2])
            if (state.get('task') or {}).get('id') == job['job_id']:
                state['task'] = {'id': job['job_id'], 'status': status, 'stage': latest['stage']}
                self._save_state(conn, job['session_id'], state)
