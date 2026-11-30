"""Expose only native draft readiness, never source bindings or private evidence."""
from services.reference_layout.native_manifest import digest


def native_layout_projection(record, structure):
    if not isinstance(record, dict):
        return None
    validation = record.get('system_validation')
    if not isinstance(validation, dict):
        return None
    if (validation.get('status') != 'DRAFT_ONLY_READY'
            or validation.get('publication_approved') is not False
            or validation.get('structure_digest') != digest(structure or {})):
        return None
    return {'status': 'DRAFT_ONLY_READY', 'publication_approved': False,
        'semantic_review': 'REVIEW', 'render_fit': 'NOT_RUN',
        'generation_scope': 'student_only'}
