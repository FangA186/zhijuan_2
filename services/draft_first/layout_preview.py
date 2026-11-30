"""Mapping compilation and preview construction for the layout worker."""
from hashlib import sha256
from pathlib import Path
from zipfile import BadZipFile
from lxml.etree import XMLSyntaxError
from .runtime import DraftRuntime, next_request
from .template_inventory import template_inventory
from .container_binding import compile_container_binding
from .render_template import render_template_docx
from .docx_helpers import pdf_from_docx
from .layout_binding_seal import seal_binding


class Stop(Exception):
    def __init__(self, status, error):
        super().__init__(error)
        self.status, self.error = status, error


def prepare_binding(job, data, source, runtime, update, emit, jobs, job_id):
    from .canonical_student_word import compile_student_word
    if data.get('canonical_student_word'):
        scoring = None if data.get('scoring_not_applicable') else data.get('scoring')
        compiled = compile_student_word(data['source']['sha256'], data['content'], data['spec'], scoring)
        if data.get('resume_compiled') and data['resume_compiled'] != compiled:
            raise ValueError('继续复核候选与当前内容、卷头、分值或模板不一致')
        update(stage='rendering', compiled_candidate=compiled)
        return compiled
    if data.get('resume_compiled') is not None:
        compiled = data['resume_compiled']
        base = compile_container_binding(source, data['content'], compiled['proposal'])
        if compiled.get('visual_edits'):
            base = seal_binding(base, compiled['visual_edits'], data['content'], compiled['proposal'])
        if base != compiled:
            raise ValueError('继续复核候选与当前内容或模板不一致')
        update(stage='rendering', compiled_candidate=compiled)
        return compiled
    if data.get('reuse_proposal') is not None:
        compiled = compile_container_binding(source, data['content'], data['reuse_proposal'])
        if data.get('reuse_visual_edits'):
            compiled = seal_binding(compiled, data['reuse_visual_edits'], data['content'], compiled['proposal'])
        update(stage='rendering', compiled_candidate=compiled)
        return compiled
    try:
        inventory = template_inventory(source)
    except (ValueError, KeyError, BadZipFile, XMLSyntaxError) as exc:
        raise Stop('FAILED', '原Word无法用于排版：' + str(exc)[:350]) from exc
    roots = [n for n in data['content']['nodes'] if n['parent_id'] is None]
    sections = sorted(roots, key=lambda n: n['order'])
    base = {'source_inventory': inventory, 'current_sections': sections,
            'current_answer_spaces': [{'node_id': n['node_id'], 'parent_id': n['parent_id'],
                'description': n['text'][:150], 'lines': len(n['text'].splitlines())}
                for n in data['content']['nodes'] if n['kind'] == 'answer_space'],
            'input_evidence': 'extracted OOXML block and paragraph inventory; page images supplied separately'}
    agent = runtime or DraftRuntime()
    for attempt in range(3):
        payload = {**base, 'previous_candidate': job.get('candidate'), 'validation_error': job.get('validation_error')}
        request = next_request(job, 'draft_layout_mapper', payload)
        job = update(active_request=request, attempts=[*job['attempts'],
               {'task_ref': request['task_ref'], 'status': 'DISPATCHING'}])
        result = agent.run(job, None, None, emit, lambda: jobs.get_by_job_id(job_id)['status'] != 'RUNNING')
        job = update(candidate=result.payload, usage={**job.get('usage', {}), request['task_ref']: dict(result.usage)},
               attempts=[*job['attempts'][:-1], {**job['attempts'][-1], 'status': result.status}])
        if result.status in {'UNKNOWN', 'TIMED_OUT'}:
            raise Stop('RECONCILING', '模型运行结果待核对，未自动重发')
        if result.status != 'SUCCEEDED':
            from services.agent_runtime.failure_messages import failure_message
            raise Stop('FAILED', failure_message(result.error_code, '版式映射失败'))
        try:
            compiled = compile_container_binding(source, data['content'], result.payload)
        except (ValueError, KeyError, TypeError) as exc:
            issue = str(exc)[:1500]
            if issue == job.get('validation_error'):
                break
            job = update(validation_error=issue)
            continue
        job = update(stage='rendering', compiled_candidate=compiled)
        return compiled
    raise Stop('FAILED', job.get('validation_error') or '版式映射未通过检查')


def review_reference_path(job, source, store):
    """Use the same safe working Word package for the reviewer's source tools."""
    root = getattr(store, 'root', None)
    if root is None:
        return None
    from .template_source_safety import normalize_source_docx
    working_copy = normalize_source_docx(source)
    asset = job['input']['source']
    if working_copy != source:
        asset = store.save('draft-layout-' + job['session_id'], 'review-reference.docx', working_copy)
    return str((Path(root) / asset['storage_key']).resolve())


def review_paths(reference_path, output, store):
    root = getattr(store, 'root', None)
    if root is None or not reference_path:
        return []
    paths = [reference_path]
    for asset in output.get('previews', []):
        if asset.get('media_type') != 'application/pdf':
            paths.append(str((Path(root) / asset['storage_key']).resolve()))
    return paths


def build_preview(job, data, source, compiled, store):
    from .canonical_student_word import (
        DOCX_MEDIA, is_canonical, public_content, read_candidate_asset, render_student_word,
    )
    from .layout_pdf_fallback import convert_and_check_pdf
    content = public_content(data['content'])
    canonical = is_canonical(compiled)
    previews = data.get('resume_previews') if canonical else None
    scoring = None if data.get('scoring_not_applicable') else data.get('scoring')
    if previews:
        files = {asset['media_type']: asset for asset in previews}
        docx = read_candidate_asset(files, DOCX_MEDIA, store)
        word_asset = files[DOCX_MEDIA]
    elif canonical:
        docx = render_student_word(source, content, data['spec'], scoring, data['assets'], store,
                                   teacher_format=data.get('teacher_document_format'))
    else:
        docx = render_template_docx(source, compiled, data['content'], data['spec'], None,
                                    data['assets'], store, confirmed=False)
        from .word_quality import assert_word_output
        assert_word_output(source, docx, data['content'])
    if not previews:
        word_asset = store.save('draft-layout-' + job['session_id'], 'layout-preview.docx', docx)
    warnings = []
    return convert_and_check_pdf(
        source, docx, word_asset, content, data, compiled, store, warnings,
        canonical=canonical, scoring=scoring, previews=previews, session_id=job['session_id'],
    )
