"""Build student/teacher artifacts independently; unknown AI results are never replayed."""
from services.api.repositories import PostgresJobRepository
from services.template_search.storage import TemplateFileStore
from .repository import DraftRepository
from .template_fonts import apply_font_profile
from .repository_base import now
from .runtime import DraftRuntime, next_request
from .docx_helpers import DOCX_MEDIA, pdf_from_docx
from .artifact_fence import artifact_job_active
from .render_student import student_docx, answer_sheet_docx
from .render_teacher import teacher_answers_docx
from .paper_delivery import ANSWER_SHEET_KINDS, answer_sheet_template, has_separate_answer_sheet


def run_artifact_job(job_id, *, repository=None, store=None, runtime=None):
    jobs = repository or PostgresJobRepository()
    drafts, store = DraftRepository(jobs), store or TemplateFileStore()
    job = jobs.get_by_job_id(job_id)
    if not job or job['status'] != 'QUEUED':
        return
    job = jobs.replace({**job, 'status': 'RUNNING', 'started_at': job.get('started_at') or now()}, job['version'])
    drafts.start_artifacts(job)
    data = job['input']
    confirmed = bool(data.get('confirmation_id'))
    from .answer_template_render import ensure_answer_binding, AnswerTemplateUnknown
    answer_error = None
    try:
        job = ensure_answer_binding(job, jobs, runtime, store)
    except AnswerTemplateUnknown as exc:
        current = jobs.get_by_job_id(job['job_id'])
        if current.get('control_interrupt') or current.get('status') != 'RUNNING':
            return
        drafts.fail_artifacts(job, 'RECONCILING', str(exc))
        return
    except Exception as exc:
        answer_error = '答题卡模板绑定失败：' + str(exc)[:350]
        job = jobs.get_by_job_id(job['job_id'])
    data = {**job['input'], 'answer_card_binding': job.get('answer_card_binding'), 'answer_card_source': job.get('answer_card_source'), 'answer_choice_columns': job.get('answer_choice_columns')}
    from .student_artifact_files import StudentArtifactFiles
    student = StudentArtifactFiles(data, store)
    for kind in data['kinds']:
        if not artifact_job_active(jobs.get_by_job_id(job['job_id'])):
            return
        if kind in ANSWER_SHEET_KINDS and not has_separate_answer_sheet(data['spec']):
            drafts.save_artifact(job, kind, error='当前作答方式无需独立答题卡')
            continue
        if answer_error and kind.startswith('answer_sheet'):
            drafts.save_artifact(job, kind, error=answer_error)
            continue
        if kind.startswith('teacher_'):
            continue
        try:
            if kind.startswith('student_') and student.enabled:
                raw, media = student.read(kind)
                _save(drafts, jobs, store, job, kind, raw, media)
                continue
            content = apply_font_profile(_docx(kind, data, store, confirmed))
            if kind.startswith('student_') and (data.get('layout_binding') or {}).get('compiled'):
                from .word_quality import assert_word_output
                assert_word_output(store.read(data['layout_binding']['source']['storage_key']), content, data['content'])
            checked_pdf = None
            if kind == 'student_pdf' and (data.get('layout_binding') or {}).get('compiled'):
                from .template_quality import check_template_output, source_reference_pdf
                source = store.read(data['layout_binding']['source']['storage_key'])
                checked_pdf = pdf_from_docx(content)
                quality = check_template_output(source, content, data['content'], source_reference_pdf(source), checked_pdf,
                    reference_mode=data['spec'].get('content_outline', {}).get('reference_content_mode', 'questions'))
                drafts.record_artifact_quality(job, quality)
                if quality['status'] != 'PASS':
                    raise ValueError('参考版式检查未通过：' + '；'.join(quality['issues']))
            raw, media = (content, DOCX_MEDIA) if kind.endswith('docx') else (checked_pdf or pdf_from_docx(content), 'application/pdf')
            _save(drafts, jobs, store, job, kind, raw, media)
        except Exception as exc:
            drafts.save_artifact(job, kind, error=str(exc)[:500])
    listening_kinds = [kind for kind in data['kinds'] if kind.startswith('teacher_listening')]
    if listening_kinds:
        try:
            from .listening_script import listening_docx
            script = (data.get('content') or {}).get('listening')
            content = listening_docx(data['content'], _companion_spec(data['spec'], data.get('layout_binding')), script)
            content = apply_font_profile(content)
            for kind in listening_kinds:
                raw, media = (content, DOCX_MEDIA) if kind.endswith('docx') else (pdf_from_docx(content), 'application/pdf')
                _save(drafts, jobs, store, job, kind, raw, media)
        except Exception as exc:
            for kind in listening_kinds:
                drafts.save_artifact(job, kind, error='教师听力稿生成失败：' + str(exc)[:400])
    teacher_kinds = [kind for kind in data['kinds'] if kind.startswith('teacher_answers')]
    if teacher_kinds:
        if not artifact_job_active(jobs.get_by_job_id(job['job_id'])):
            return
        try:
            answers = job.get('teacher_source') or _answers(job, jobs, runtime or DraftRuntime())
            drafts.record_teacher_source(job, answers)
        except _UnknownResult:
            drafts.fail_artifacts(job, 'RECONCILING', '教师答案结果待核对；学生文件保留，未自动重发')
            return
        except Exception as exc:
            for kind in teacher_kinds:
                drafts.save_artifact(job, kind, error='教师答案生成失败：' + str(exc)[:400])
            return
        for kind in teacher_kinds:
            try:
                content = teacher_answers_docx(data['content'], _companion_spec(data['spec'], data.get('layout_binding')), data.get('scoring'), answers)
                content = apply_font_profile(content)
                raw, media = (content, DOCX_MEDIA) if kind.endswith('docx') else (pdf_from_docx(content), 'application/pdf')
                _save(drafts, jobs, store, job, kind, raw, media)
            except Exception as exc:
                drafts.save_artifact(job, kind, error=str(exc)[:500])


def _docx(kind, data, store, confirmed):
    if confirmed:
        from .layout_admission import assert_standard_final
        assert_standard_final(data['spec'])
        if (data['spec'].get('layout_preferences') or {}).get('source') == 'reference_major_layout_v1' and not (data.get('layout_binding') or {}).get('compiled'):
            raise ValueError('参考版式缺少实际内容绑定，不能回退通用定稿')
    if kind.startswith('student_') and (data.get('layout_binding') or {}).get('compiled'):
        from .render_template import render_template_docx
        from hashlib import sha256
        layout = data['layout_binding']
        source = store.read(layout['source']['storage_key'])
        if sha256(source).hexdigest() != layout['source']['sha256']:
            raise ValueError('模板来源hash已变化')
        return render_template_docx(source, layout['compiled'], data['content'], data['spec'],
                                    data.get('scoring'), data['assets'], store, confirmed=confirmed)
    if kind.startswith('student_'):
        return student_docx(data['content'], data['spec'], data.get('scoring'), data['assets'], store,
                            confirmed=confirmed)
    if answer_sheet_template(data['spec']):
        if not data.get('answer_card_binding'):
            raise ValueError('答题卡模板尚未绑定，不能回退通用样式')
        from .answer_template_render import render_answer_template
        return render_answer_template(data, data['answer_card_binding'], store, confirmed)
    return answer_sheet_docx(data['content'], _companion_spec(data['spec'], data.get('layout_binding')), data.get('scoring'), data['assets'], store,
                             confirmed=confirmed)


def _answers(job, jobs, runtime):
    request = next_request(job, 'answer_author', {'phase': 'teacher_answers', **job['input']})
    latest = jobs.get_by_job_id(job['job_id'])
    job = jobs.replace({**latest, 'active_request': request,
        'attempts': [*latest.get('attempts', []), {'task_ref': request['task_ref'], 'status': 'DISPATCHING'}]},
        latest['version'])

    def emit(event):
        if event.get('event') in {'run_admitted', 'hermes_run_admitted'}:
            current = jobs.get_by_job_id(job['job_id'])
            jobs.replace({**current, 'hermes_run_id': event.get('run_id') or event.get('session_id')},
                         current['version'])

    result = runtime.run(job, None, None, emit, lambda: False)
    if result.status in {'UNKNOWN', 'TIMED_OUT'}:
        raise _UnknownResult()
    if result.status != 'SUCCEEDED' or not isinstance(result.payload, dict):
        raise ValueError(result.error_code or '教师答案调用失败')
    return result.payload


def _save(drafts, jobs, store, job, kind, data, media):
    if not artifact_job_active(jobs.get_by_job_id(job['job_id'])):
        return
    with jobs.psycopg.connect(jobs.dsn) as conn:
        artifact_id = conn.execute('SELECT artifact_id FROM draft_first_artifacts WHERE job_id=%s AND kind=%s',
                                   (job['job_id'], kind)).fetchone()[0]
    filename = kind + ('.docx' if media == DOCX_MEDIA else '.pdf')
    record = store.save('draft-first-' + job['session_id'], filename, data, media_type=media,
                        asset_id=artifact_id)
    drafts.save_artifact(job, kind, storage_key=record['storage_key'], media=media, data=data)


class _UnknownResult(Exception):
    pass


def _companion_spec(spec, binding=None):
    return {**spec, 'layout_preferences': {'source': 'standard_draft_v1',
            'layout_status': 'STANDARD_SELECTED', 'paper_size': 'A4', 'columns': 1,
            'body_east_asia': (spec.get('layout_preferences') or {}).get('body_east_asia','宋体'),
            'typography': ((binding or {}).get('compiled') or {}).get('typography')}}
