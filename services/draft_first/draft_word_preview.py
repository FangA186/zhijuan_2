"""Build an editable preview from the saved public draft without changing its state."""
from hashlib import sha256

from services.template_search.storage import TemplateFileStore
from services.workbench.repository import WorkbenchConflict

from .canonical_student_word import (
    DOCX_MEDIA, current_scoring, is_canonical, matches, read_candidate_asset, render_student_word,
)
from .input import _reference_docx
from .document_format_origin import explicit_document_format
from .layout_override_store import read_layout_override
from .layout_source import layout_structure, validate_layout_source
from .layout_state import selected_layout
from .render_student import student_docx
from .template_fonts import apply_font_profile


def draft_word_preview(repo, sid, revision):
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        state = repo._session(conn, sid)[2]
        spec, current_revision, scoring_revision = repo._draft(conn, sid)
        if not current_revision:
            raise ValueError('请先生成试卷内容。')
        if current_revision != revision:
            raise WorkbenchConflict('初稿已更新，请刷新后重试。')
        content = repo._public_content(repo._content(conn, sid, revision))
        teacher_format = explicit_document_format(conn, sid, content)
        selected = selected_layout(conn, sid)
        score_row = conn.execute(
            'SELECT plan FROM draft_first_scoring_revisions WHERE session_id=%s AND revision=%s',
            (sid, scoring_revision)).fetchone() if scoring_revision else None
        job_id = state.get('draft_layout_job_id')
        candidate_row = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s',
                                     ('draft-layout:' + job_id,)).fetchone() if job_id else None
    scoring = current_scoring(score_row[0] if score_row else None, revision)
    assets = {item['id']: item for item in state.get('files', []) if item.get('storage_key')}
    assets.update(state.get('draft_diagram_assets', {}))
    store = TemplateFileStore()
    override = read_layout_override(state, revision, scoring_revision, store)
    if override is not None:
        return override
    template = _native_source(state, spec)
    if template is not None:
        compiled = (selected or {}).get('compiled')
        source_hash = sha256(template).hexdigest()
        if is_canonical(compiled) and matches(compiled, source_hash, content, spec, scoring):
            raw = _available_word(selected.get('student_files'), store)
            if raw is not None:
                return raw
        job = candidate_row[0] if candidate_row else {}
        result = (job.get('result') or job.get('preview_candidate') or {}) if job.get('session_id') == sid else {}
        compiled = result.get('compiled')
        if is_canonical(compiled) and matches(compiled, source_hash, content, spec, scoring):
            files = {asset['media_type']: asset for asset in result.get('previews', [])}
            raw = _available_word(files, store)
            if raw is not None:
                return raw
        return render_student_word(template, content, spec, scoring, assets, store,
                                   teacher_format=teacher_format)
    return apply_font_profile(student_docx(content, spec, scoring, assets, store,
                                           confirmed=False, show_scores=True))


def recognize_word_preview_slots(repo, sid, revision, *, slot_mapper=None):
    """Explicitly run AI slot recognition once for a non-standard template and verify preview."""
    from .word_inplace.preview_v2.slot_cache import recognize_and_cache_slots
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        state = repo._session(conn, sid)[2]
        spec, current_revision, scoring_revision = repo._draft(conn, sid)
        if not current_revision:
            raise ValueError('请先生成试卷内容。')
        if current_revision != revision:
            raise WorkbenchConflict('初稿已更新，请刷新后重试。')
        content = repo._public_content(repo._content(conn, sid, revision))
        teacher_format = explicit_document_format(conn, sid, content)
        score_row = conn.execute(
            'SELECT plan FROM draft_first_scoring_revisions WHERE session_id=%s AND revision=%s',
            (sid, scoring_revision)).fetchone() if scoring_revision else None
    scoring = current_scoring(score_row[0] if score_row else None, revision)
    assets = {item['id']: item for item in state.get('files', []) if item.get('storage_key')}
    assets.update(state.get('draft_diagram_assets', {}))
    template = _native_source(state, spec)
    if template is None:
        raise ValueError('当前试卷未绑定参考 Word 模板，无需 AI 识别。')
    recognized = recognize_and_cache_slots(template, content, slot_mapper=slot_mapper)
    render_student_word(template, content, spec, scoring, assets, TemplateFileStore(),
                        teacher_format=teacher_format)
    return {
        'ok': True,
        'cached': bool(recognized.get('cached')),
        'header_end_index': recognized['header_end_index'],
        'frame_start_index': recognized['frame_start_index'],
        'heading_count': len(recognized.get('heading_indices') or []),
        'question_count': len(recognized.get('question_start_indices') or []),
    }


def _available_word(files, store):
    try:
        return read_candidate_asset(files, DOCX_MEDIA, store)
    except WorkbenchConflict:
        return None  # An editable preview can be rebuilt even when an old candidate is unavailable.


def _native_source(state, spec):
    if (spec.get('layout_preferences') or {}).get('source') == 'standard_draft_v1':
        return None  # Explicit standard-layout selection is still supported.
    try:
        structure = layout_structure(state, spec)
    except ValueError:
        frozen = ((spec.get('layout_preferences') or {}).get('layout_profile') or {}).get('source') or {}
        if frozen.get('converted_sha256'):
            raise
        outline = spec.get('content_outline') or {}
        expected = outline.get('reference_template_id')
        if outline.get('reference_structure_deferred') is True and expected and state.get('material_reference_id') == expected:
            structure = {'template_id': expected, 'header': {}, 'layout': {}, 'sections': [],
                         'unresolved': [], 'structure_deferred': True}
        else:
            return None
    source, refs = _reference_docx(structure)
    if source is None:
        if (refs or {}).get('read_status') == 'READ_FAILED':
            raise ValueError('参考 Word 无法读取，请恢复来源文件。')
        frozen = ((spec.get('layout_preferences') or {}).get('layout_profile') or {}).get('source') or {}
        if frozen.get('converted_sha256'):
            raise WorkbenchConflict('当前参考 Word 来源已变化，请重新确认模板。')
        return None
    validate_layout_source(structure, spec, refs)
    return source
