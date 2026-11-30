"""Content-free draft readiness; no old reference preview is a student output."""
from .plan_resume_guard import digest


def pdf_component_projection(state):
    record=state.get('pdf_component_template') or {};binding=record.get('binding') or {}
    structure=state.get('structure') or {}
    if (record.get('status')!='DRAFT_ONLY_READY' or record.get('publication_approved') is not False
            or binding.get('structure_digest')!=digest(structure)
            or binding.get('digest')!=digest({k:v for k,v in binding.items() if k!='digest'})
            or record.get('source_basis',{}).get('reference_record_digest')!=digest(state.get('reference_layout') or {})):
        return None
    return {'status':'DRAFT_ONLY_READY','template_id':structure['template_id'],'structure_version':structure['version'],
        'version':binding['layout_version'],'source_sha256':binding['source_sha256'],'layout_hash':binding['digest']}
