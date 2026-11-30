"""Versioned selected layout overlays; frozen historical specs are never rewritten."""
from copy import deepcopy


def selected_layout(conn, sid):
    row = conn.execute('SELECT b.revision,b.layout_revision,b.content_revision,b.binding_hash,b.mapping '
        'FROM draft_first_sessions s JOIN draft_first_layout_bindings b ON b.session_id=s.session_id '
        'AND b.revision=s.binding_revision WHERE s.session_id=%s', (sid,)).fetchone()
    if not row:
        return None
    return {'binding_revision': row[0], 'layout_revision': row[1], 'content_revision': row[2],
            'binding_hash': row[3], **deepcopy(row[4])}


def effective_spec(conn, sid, spec):
    layout = selected_layout(conn, sid)
    if not layout:
        return spec
    result = deepcopy(spec)
    result['layout_preferences'] = {**layout['preferences'], 'layout_revision': layout['layout_revision'],
        'binding_revision': layout['binding_revision'], 'binding_hash': layout['binding_hash']}
    font_version = (layout.get('compiled') or {}).get('font_profile_version')
    if font_version:
        result['layout_preferences']['font_profile_version'] = font_version
    return result


def public_layout(conn, sid, content_revision, content=None, spec=None, scoring=None):
    from .canonical_student_word import is_canonical, matches
    selected = selected_layout(conn, sid)
    row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'session_id'=%s "
        "AND snapshot->>'job_kind'='draft_layout' ORDER BY snapshot->>'created_at' DESC LIMIT 1", (sid,)).fetchone()
    job = row[0] if row else None
    result = {'selected': None, 'job': None}
    if selected:
        result['selected'] = {k: selected[k] for k in ('layout_revision', 'binding_revision', 'content_revision')}
        result['selected']['source_job_id'] = selected.get('prepared_from_job_id')
        result['selected']['strategy'] = selected['preferences']['source']
        unscored = bool(selected.get('scoring_not_applicable'))
        result['selected']['scoring_not_applicable'] = unscored
        compiled = selected.get('compiled')
        stale = bool(compiled) and selected['content_revision'] != content_revision
        if compiled and content is not None and spec is not None:
            stale = not is_canonical(compiled) or not matches(compiled, selected['source']['sha256'],
                                                               content, spec, None if unscored else scoring)
        result['selected']['stale'] = stale
    if job:
        from .layout_versions import RENDERER_VERSION
        compiled = (job.get('result') or {}).get('compiled') or {}
        renderer = compiled.get('renderer')
        quality = (job.get('result') or {}).get('quality')
        if (job['input'].get('format') or 'word_pdf') == 'word':
            from .word_inplace import RENDERER as WORD_RENDERER
            from .word_inplace.preview_v2 import RENDERER as FALLBACK_RENDERER
            compatible = renderer in {WORD_RENDERER, FALLBACK_RENDERER} and quality is not None
        else:
            compatible = renderer == RENDERER_VERSION and is_canonical(compiled) and quality is not None
        input_current = compatible
        unscored = bool(job['input'].get('scoring_not_applicable'))
        if is_canonical(compiled) and content is not None and spec is not None:
            input_current = matches(compiled, job['input']['source']['sha256'], content, spec,
                                    None if unscored else scoring)
        from .layout_continuation import needs_local_redraw
        from .layout_adoption_guard import preview_ready_for_teacher
        previews_list = (job.get('result') or {}).get('previews', [])
        word_ready = any(a.get('media_type') != 'application/pdf' for a in previews_list)
        pdf_ready = any(a.get('media_type') == 'application/pdf' for a in previews_list)
        result['job'] = {'teacher_confirmable': compatible and input_current and preview_ready_for_teacher(job),
            'rebuild_available': needs_local_redraw(job) or job['status'] in {'COMPLETED', 'FAILED', 'PAUSED'},
            'quality': quality, 'renderer_current': compatible, 'input_current': input_current,
            'word_ready': word_ready, 'pdf_ready': pdf_ready,
            'scoring_revision': (job['input'].get('scoring') or {}).get('revision') or 0,
            'scoring_not_applicable': unscored,
            'job_id': job['job_id'], 'format': job['input'].get('format') or 'word_pdf', 'word_only': (job['input'].get('format') or 'word_pdf') == 'word', 'header_revision': ((job['input'].get('spec') or {}).get('paper_header') or {}).get('revision'), 'spec_revision': (job['input'].get('spec') or {}).get('revision'), 'status': job['status'], 'error': job.get('error'),
            'content_revision': job['input']['content']['revision'],
            'visual_review': (job.get('result') or {}).get('visual_review') or job.get('visual_review'),
            'candidate_sha256': (job.get('result') or {}).get('candidate_sha256'),
            'previews': [{'format': 'pdf' if a['media_type'] == 'application/pdf' else 'docx',
                'url': f"/v1/workbench/sessions/{sid}/layout-jobs/{job['job_id']}/preview/{i}"}
                for i, a in enumerate((job.get('result') or {}).get('previews', []))]}
    return result
