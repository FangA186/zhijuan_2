"""Derive collision-free requirements from a job's unchanged frozen native source."""
from copy import deepcopy
from .native_requirements import content_requirements
from .native_template_workflow import freeze_native


def effective_native_slot(job, slot, repository=None):
    snapshot = job.get('reference_layout_snapshot') or {}
    if snapshot.get('mode') == 'pdf_components':
        from .pdf_component_workflow import job_pdf_context
        from .pdf_component_requirements import attach_pdf_requirements
        _,record=job_pdf_context(job,repository)
        return attach_pdf_requirements(slot,record['binding'])
    if snapshot.get('mode') != 'native':
        return deepcopy(slot)
    from services.exam.generation_mode import validate_job_mode
    if validate_job_mode(job) != 'student_only':
        raise ValueError('NATIVE_EFFECTIVE_SLOT_REQUIRES_STUDENT_ONLY')
    from .repository import WorkbenchRepository
    from services.template_documents.repository import TemplateDocumentRepository
    session = WorkbenchRepository(repository).get(job.get('workbench_session_id'))
    if not session or session['exam_id'] != job['exam_id']:
        raise ValueError('NATIVE_EFFECTIVE_SLOT_SESSION_CHANGED')
    state = session['state']
    structure, native = state['structure'], state['native_template']
    bundle = TemplateDocumentRepository(repository).get_source_bundle(structure['template_id']) or {}
    from services.reference_layout.fidelity_policy import identity
    if freeze_native(native, structure, bundle) != identity(snapshot):
        raise ValueError('NATIVE_EFFECTIVE_SLOT_SNAPSHOT_CHANGED')
    from .plan_native_overlay import validate_native_overlay
    result = project_frozen_slot(slot, native, allow_unbound=validate_native_overlay(job, slot))
    from .native_prelude_public import public_atomic_masses
    from .native_display_frames import display_frame_map, attach_display_frames
    from .native_template_workflow import native_source
    source = native_source(bundle, normalization=native.get('source_normalization'))
    frames = display_frame_map(native, source)
    attach_display_frames(result, frames)
    from .native_shared_choices import attach_shared_choice_bank
    attach_shared_choice_bank(result,native,source,structure)
    from .native_inline_requirements import attach_inline_sequence
    attach_inline_sequence(result,native)
    from .native_task_requirements import attach_task_requirements
    attach_task_requirements(result, native, structure)
    if snapshot.get('fidelity_policy') == 'major_layout_v1':
        from .native_inline_requirements import allow_major_text_variation
        allow_major_text_variation(result)
    from .native_text_format_requirements import format_map,attach_text_formats
    if job.get('spec_snapshot',{}).get('subject_label')=='语文':
        attach_text_formats(result,format_map(native,source))
        from .native_blank_grid_requirements import blank_grid_map,attach_blank_grids
        attach_blank_grids(result,blank_grid_map(native,source))
    masses = public_atomic_masses(native)
    if masses: result['public_atomic_masses'] = masses
    return result


def project_frozen_slot(slot, native, *, allow_unbound=False):
    """Legacy frozen lists must exactly match the source derivation; never infer owners."""
    args = (native['manifest'], native['question_slots'], native.get('asset_semantics'))
    profile = native.get('semantic_profile')
    legacy = content_requirements(*args, project_components=False, semantic_profile=profile)
    effective = content_requirements(*args, semantic_profile=profile)
    from .native_requirements import answer_space_requirements
    spaces = answer_space_requirements(native['manifest'], native['question_slots'], profile)
    result = deepcopy(slot)
    def visit(item):
        key = item.get('material_group_id') if item.get('kind') == 'material_group' else item.get('template_slot_id')
        if key not in effective:
            raise ValueError('NATIVE_EFFECTIVE_SLOT_OWNER_MISSING')
        before = item.get('native_content_requirements')
        if before != legacy[key] and before != effective[key] and not (allow_unbound and before is None):
            raise ValueError('NATIVE_EFFECTIVE_SLOT_REQUIREMENTS_CHANGED')
        item['native_content_requirements'] = deepcopy(effective[key])
        if allow_unbound: item['answer_space_lines'] = spaces[key]
        for child in item.get('child_slots', []):
            visit(child)
    visit(result)
    return result
