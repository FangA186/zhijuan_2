"""Freeze the student file inputs for draft export or confirmed delivery."""
from services.template_search.storage import TemplateFileStore

from .canonical_student_word import current_candidate


def student_artifact_inputs(sid, state, layout, content, spec, scoring, confirmation_id):
    if confirmation_id:
        if (spec.get('layout_preferences') or {}).get('source') != 'reference_major_layout_v1':
            return {}
        return {'student_files': current_candidate(layout, content, spec, scoring, TemplateFileStore())}
    from .draft_word_preview import _native_source
    source = _native_source(state, spec)
    if source is None:
        return {}
    from hashlib import sha256
    from .canonical_student_word import is_canonical, matches
    compiled = (layout or {}).get('compiled')
    source_hash = sha256(source).hexdigest()
    if is_canonical(compiled) and matches(compiled, source_hash, content, spec, scoring):
        return {'student_files': layout['student_files']}
    record = TemplateFileStore().save('draft-layout-' + sid, 'reference.docx', source)
    return {'student_source': record}
