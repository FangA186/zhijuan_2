"""Frozen source identity for PDF-component student-only generation."""
from copy import deepcopy
import hashlib
from .plan_resume_guard import digest
from services.template_search.storage import TemplateFileStore


def freeze_pdf_components(state,bundle,store=None):
    record=state.get('pdf_component_template') or {};binding=record.get('binding') or {}
    structure=state.get('structure') or {};basis=record.get('source_basis') or {}
    if (record.get('status')!='DRAFT_ONLY_READY' or record.get('publication_approved') is not False
            or binding.get('digest')!=digest({k:v for k,v in binding.items() if k!='digest'})
            or binding.get('structure_digest')!=digest(structure)
            or basis.get('reference_record_digest')!=digest(state.get('reference_layout') or {})
            or basis.get('bundle_digest')!=digest(bundle)):
        raise ValueError('PDF_COMPONENT_BINDING_STALE')
    store=store or TemplateFileStore()
    from .pdf_component_source import read_pdf_source
    _,pdf=read_pdf_source({'state':state},bundle,store)
    if hashlib.sha256(pdf).hexdigest()!=basis.get('primary_pdf_sha256'):
        raise ValueError('PDF_COMPONENT_PRIMARY_CHANGED')
    backgrounds=record.get('backgrounds') or []
    if [b['page'] for b in backgrounds]!=[p['page'] for p in binding['pages']]:
        raise ValueError('PDF_COMPONENT_FURNITURE_COVERAGE')
    for b in backgrounds:
        if hashlib.sha256(store.read(b['storage_key'])).hexdigest()!=b['sha256']:
            raise ValueError('PDF_COMPONENT_FURNITURE_CHANGED')
    return {'mode':'pdf_components','template_id':structure['template_id'],
        'structure_digest':digest(structure),'structure_version':structure['version'],
        'component_digest':binding['digest'],'source_basis_digest':digest(basis),
        'backgrounds_digest':digest(backgrounds),'source_sha256':binding['source_sha256']}


def job_pdf_context(job,repository=None):
    from .repository import WorkbenchRepository
    from services.template_documents.repository import TemplateDocumentRepository
    from services.exam.generation_mode import validate_job_mode
    if validate_job_mode(job)!='student_only':raise ValueError('PDF_COMPONENT_STUDENT_ONLY_REQUIRED')
    session=WorkbenchRepository(repository).get(job.get('workbench_session_id'))
    if not session or session['exam_id']!=job['exam_id']:raise ValueError('PDF_COMPONENT_SESSION_CHANGED')
    bundle=TemplateDocumentRepository(repository).get_source_bundle(session['state']['structure']['template_id']) or {}
    if freeze_pdf_components(session['state'],bundle)!=job.get('reference_layout_snapshot'):
        raise ValueError('PDF_COMPONENT_JOB_SNAPSHOT_CHANGED')
    return session,session['state']['pdf_component_template']


def pdf_render_context(session,job):
    current,record=job_pdf_context(job)
    # The reconciler sets its local workflow stage to rendering before calling
    # us. Match the persisted version and source-bearing fields, not that local
    # presentation transition; final registration still uses session CAS.
    if (current['version']!=session['version'] or current['exam_id']!=session['exam_id']
            or any(current['state'].get(k)!=session['state'].get(k)
                for k in ('structure','reference_layout','pdf_component_template'))):
        raise ValueError('PDF_COMPONENT_RENDER_STATE_CHANGED')
    return {'backend':'pdf_components_v1','pdf_component_template':deepcopy(record)},None


def render_pdf_generated(job,rows,layout,structure):
    from .pdf_component_renderer import render_pdf_components
    record=layout['pdf_component_template'];store=TemplateFileStore()
    backgrounds={b['page']:{'png':store.read(b['storage_key']),'sha256':b['sha256']} for b in record['backgrounds']}
    by_id={r['slot_id']:r['candidate']['public'] for r in rows}
    questions=[by_id[s['slot_id']] for s in job['plan_snapshot']['slots']]
    return render_pdf_components(record['binding'],questions,job['spec_snapshot'],structure,reviewed_backgrounds=backgrounds)
