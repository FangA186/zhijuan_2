"""Fixed-version artifact jobs and guarded download manifests."""
import copy
from uuid import uuid4
from services.workbench.repository import WorkbenchConflict
from .repository_base import now
from .layout_profile import layout_fingerprint
from .paper_delivery import ANSWER_SHEET_KINDS, PAPER_ONLY, answer_sheet_template, has_separate_answer_sheet
from .student_artifact_inputs import student_artifact_inputs

STUDENT_KINDS = {'student_docx', 'student_pdf'} | ANSWER_SHEET_KINDS
TEACHER_KINDS = {'teacher_answers_docx', 'teacher_answers_pdf', 'teacher_listening_docx', 'teacher_listening_pdf'}


class DraftArtifactMixin:
    def admit_artifacts(self, sid, version, key, request):
        kinds = request['kinds']
        if not kinds or len(set(kinds)) != len(kinds) or not set(kinds) <= STUDENT_KINDS | TEACHER_KINDS:
            raise ValueError('产物类型为空、重复或不受支持')
        command = 'draft-artifacts:' + sid + ':' + key
        request_hash = self.hash([sid, version, request])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, sid)
            prior = self._prior(conn, sid, command, request_hash)
            if prior:
                return prior['job_id']
            row = self._session(conn, sid, lock=True)
            if row[1] != version:
                raise WorkbenchConflict('会话已变化，请重新读取后生成文件')
            self._assert_idle(conn, row[2])
            spec, content_rev, scoring_rev = self._draft(conn, sid, lock=True)
            needs_answer_sheet = bool(ANSWER_SHEET_KINDS.intersection(kinds))
            if needs_answer_sheet and not has_separate_answer_sheet(spec):
                raise ValueError('当前作答方式无需独立答题卡')
            answer_template = answer_sheet_template(spec)
            if needs_answer_sheet and answer_template and request.get('authorize_answer_template_model') is not True:
                raise ValueError('按照答题卡模板排版需要明确允许AI绑定调用')
            layout_changed = False
            if request.get('reference_pdf_layout'):
                if request.get('confirmation_id') or set(kinds) != {'student_docx', 'student_pdf'} or not content_rev:
                    raise ValueError('PDF 版式须先生成学生卷 Word 和 PDF 预览')
                from .pdf_layout_binding import bind_pdf_layout
                layout_changed = bind_pdf_layout(self, conn, sid, row[2], content_rev)
                spec,content_rev,scoring_rev = self._draft(conn, sid)
            from .layout_state import selected_layout
            selected = selected_layout(conn, sid)
            confirmation_id = request.get('confirmation_id')
            if confirmation_id:
                from .paper_delivery import assert_combined_layout
                assert_combined_layout(spec, selected)
                from .layout_admission import assert_standard_final
                assert_standard_final(spec)
                confirmation = conn.execute('SELECT content_revision,scoring_revision,status,layout_version FROM '
                    'draft_first_confirmations WHERE confirmation_id=%s AND session_id=%s',
                    (confirmation_id, sid)).fetchone()
                if (not confirmation or confirmation[2] != 'CONFIRMED'
                        or confirmation[0] != content_rev
                        or (confirmation[1] or 0) != scoring_rev
                        or (selected and confirmation[3] != layout_fingerprint(spec.get('layout_preferences'))['version'])):
                    raise WorkbenchConflict('客户确认版本已变化，不能作为当前定稿生成')
            elif set(kinds) - STUDENT_KINDS:
                raise ValueError('教师文件必须绑定客户确认版本')
            content = self._content(conn, sid, content_rev)
            from .answerability_repository import require_answerability
            require_answerability(conn, sid, content, spec)
            scoring = self._scoring(conn, sid, scoring_rev) if scoring_rev else None
            student_input = student_artifact_inputs(sid, row[2], selected, content, spec, scoring,
                                                    confirmation_id) if {'student_docx', 'student_pdf'} & set(kinds) else {}
            if student_input.get('student_source'):
                from .document_format_origin import explicit_document_format
                student_input['teacher_document_format'] = explicit_document_format(conn, sid, content)
            assets = {f['id']: {'storage_key': f.get('storage_key'), 'sha256': f.get('sha256')}
                      for f in row[2].get('files', []) if f.get('storage_key')}
            assets.update(row[2].get('draft_diagram_assets', {}))
            student_policy = 'standard_draft_v2_compact'
            if selected and (selected.get('compiled') or selected['preferences']['source'] == 'reference_pdf_major_v1'):
                student_policy = selected['preferences']['source']
            job_id = str(uuid4())
            job = {'job_id': job_id, 'exam_id': 'draft-first:' + job_id, 'target_exam_id': row[0],
                   'session_id': sid, 'job_kind': 'draft_artifact', 'status': 'QUEUED', 'stage': 'artifacts',
                   'version': 1, 'created_at': now(), 'updated_at': now(), 'started_at': None,
                   'input': {'content': content, 'scoring': scoring, 'spec': spec, 'assets': assets,
                             'layout': layout_fingerprint(spec.get('layout_preferences')),
                             'render_policies': {'student': student_policy,
                                **({'answer_sheet': 'uploaded_answer_template_v1' if answer_template else 'companion_a4_v1'}
                                   if has_separate_answer_sheet(spec) else {}), 'teacher_answers': 'teacher_a4_v1'},
                             'font_profile_version': __import__('services.draft_first.template_fonts', fromlist=['VERSION']).VERSION, 'layout_binding': selected,
                             'confirmation_id': confirmation_id, 'kinds': kinds, **student_input}}
            if set(kinds) & TEACHER_KINDS:
                from .cached_teacher_source import cached_teacher_source
                job.update(cached_teacher_source(conn, sid, job['input']))
            self._insert_job(conn, job)
            for kind in kinds:
                artifact_id = str(uuid4())
                audience = 'teacher' if kind in TEACHER_KINDS else 'student'
                conn.execute('INSERT INTO draft_first_artifacts(artifact_id,session_id,job_id,kind,audience,'
                    'status,content_revision,scoring_revision,confirmation_id,layout_revision,layout_hash,binding_revision,binding_hash) '
                    'VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                    (artifact_id, sid, job_id, kind, audience, 'QUEUED', content_rev,
                     scoring_rev or None, confirmation_id, (selected or {}).get('layout_revision'),
                     ((selected or {}).get('preferences', {}).get('layout_profile') or {}).get('layout_hash'),
                     (selected or {}).get('binding_revision'), (selected or {}).get('binding_hash')))
            state = copy.deepcopy(row[2])
            state['task'] = {'id': job_id, 'status': 'QUEUED', 'stage': 'artifacts'}
            state['draft_first'] = {**state.get('draft_first', {}), 'job_id': job_id, 'job_status': 'QUEUED'}
            if layout_changed:
                state['draft_first'].update(confirmation_id=None, status='EDITABLE_DRAFT')
            self._save_state(conn, sid, state)
            self._command(conn, command, sid, version, request_hash, {'job_id': job_id})
            return job_id

    def start_artifacts(self, job):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn, job['session_id'])
            conn.execute("UPDATE draft_first_artifacts SET status='BUILDING',updated_at=now() WHERE job_id=%s AND status='QUEUED'",
                         (job['job_id'],))

    def record_teacher_source(self, job, answers):
        import json
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            latest['teacher_source'] = answers
            self._set_job(conn, latest)

    def save_artifact(self, job, kind, *, storage_key=None, media=None, data=None, error=None):
        import hashlib
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            from .artifact_fence import artifact_job_active
            current = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE', (job['exam_id'],)).fetchone()
            if not current or not artifact_job_active(current[0]):
                return
            status = 'FAILED' if error else 'READY'
            conn.execute('UPDATE draft_first_artifacts SET status=%s,storage_key=%s,media_type=%s,'
                "byte_length=%s,sha256=%s,error=%s,updated_at=now() WHERE job_id=%s AND kind=%s AND status!='STALE'",
                (status, storage_key, media, len(data) if data else None,
                 hashlib.sha256(data).hexdigest() if data else None, error, job['job_id'], kind))
            rows = conn.execute('SELECT status FROM draft_first_artifacts WHERE job_id=%s', (job['job_id'],)).fetchall()
            if all(row[0] in {'READY', 'FAILED', 'STALE'} for row in rows):
                latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                      (job['exam_id'],)).fetchone()[0]
                complete = all(row[0] == 'READY' for row in rows)
                latest.update(status='COMPLETED' if complete else 'PARTIAL_FAILED', stage='completed',
                              result={'ready': sum(r[0] == 'READY' for r in rows), 'total': len(rows)})
                self._set_job(conn, latest)
                self._publish_artifacts(conn, job['session_id'], latest)

    def fail_artifacts(self, job, status, error):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                                  (job['exam_id'],)).fetchone()[0]
            latest.update(status=status, error=error, stage='reconciling' if status == 'RECONCILING' else 'failed')
            self._set_job(conn, latest)
            self._publish_artifacts(conn, job['session_id'], latest)

    def _publish_artifacts(self, conn, sid, job):
        row = self._session(conn, sid, lock=True)
        if (row[2].get('task') or {}).get('id') != job['job_id']:
            return
        _, content_revision, scoring_revision = self._draft(conn, sid)
        frozen = job.get('input', {})
        if (frozen.get('content', {}).get('revision'), (frozen.get('scoring') or {}).get('revision', 0)) != (content_revision, scoring_revision):
            return
        from .layout_state import selected_layout
        current = selected_layout(conn, sid) or {}
        if (frozen.get('layout_binding') or {}).get('binding_revision', 0) != current.get('binding_revision', 0):
            return
        state = copy.deepcopy(row[2])
        state['task'] = {'id': job['job_id'], 'status': job['status'], 'stage': 'artifacts'}
        state['draft_first'] = {**state.get('draft_first', {}), 'job_id': job['job_id'],
                                'job_status': job['status'], 'artifact_result': job.get('result')}
        self._save_state(conn, sid, state)

    def artifact(self, sid, artifact_id):
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute('SELECT a.kind,a.audience,a.status,a.content_revision,a.scoring_revision,'
                'a.storage_key,a.media_type,a.byte_length,a.sha256,d.content_revision,d.scoring_revision,'
                "a.binding_revision,d.binding_revision,d.spec->'paper_delivery'->>'mode' "
                'FROM draft_first_artifacts a JOIN draft_first_sessions d ON d.session_id=a.session_id '
                'WHERE a.artifact_id=%s AND a.session_id=%s', (artifact_id, sid)).fetchone()
        if not row or row[2] != 'READY' or (row[3], row[4] or 0) != (row[9], row[10]) or (row[11] or 0) != row[12]:
            raise ValueError('文件不存在或已过期')
        if row[0] in ANSWER_SHEET_KINDS and row[13] == PAPER_ONLY:
            raise ValueError('文件不存在或已过期')
        return {'kind': row[0], 'audience': row[1], 'storage_key': row[5], 'media_type': row[6],
                'byte_length': row[7], 'sha256': row[8]}

    def record_artifact_quality(self, job, quality):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            latest = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE', (job['exam_id'],)).fetchone()[0]
            latest['artifact_quality'] = quality
            self._set_job(conn, latest)
