"""Read-only closure repair candidates from frozen projections, without source prose."""
from services.exam.generation_mode import validate_job_mode
from .native_effective_slot import project_frozen_slot
from .progress import slot_leaf_count


def shape_targets(job, native, rows, frames=None, *, repository=None):
    if (job.get('status') not in {'COMPLETED', 'PARTIAL_FAILED'} or validate_job_mode(job) != 'student_only'
            or (job.get('reference_layout_snapshot') or {}).get('mode') != 'native'):
        return []
    by_slot = {row['slot_id']: row for row in rows}
    found, offset = [], 0
    for slot in job['slots']:
        row = by_slot.get(slot['slot_id'])
        if row:
            if repository is not None:
                from .native_effective_slot import effective_native_slot
                effective = effective_native_slot(job, slot, repository)
            else:
                effective = project_frozen_slot(slot, native, allow_unbound=bool(job.get('native_layout_overlay')))
            if frames is not None:
                from .native_display_frames import attach_display_frames
                attach_display_frames(effective, frames)
            from services.exam.student_generation_input import component_shape_matches
            if not component_shape_matches(row['candidate']['public'], effective):
                found.append({'slot_id': slot['slot_id'], 'number': offset+1})
        offset += slot_leaf_count(slot)
    return found


def shape_repair_fields(job, state, repo):
    if not job or job.get('job_kind') or not state.get('native_template') or job.get('status') not in {'COMPLETED','PARTIAL_FAILED'}: return {}
    try:
        from services.template_documents.repository import TemplateDocumentRepository
        from .native_template_workflow import native_source
        from .native_display_frames import display_frame_map
        bundle = TemplateDocumentRepository(repo).get_source_bundle(state['structure']['template_id'])
        native = state['native_template']
        frames = display_frame_map(native, native_source(bundle, normalization=native.get('source_normalization')))
        targets = shape_targets(job, native, repo.results(job['job_id']), frames, repository=repo)
    except (KeyError, TypeError, ValueError): return {}
    if not targets: return {}
    return {'generation_shape_repair': {'eligible': True, 'generation_job_id': job['job_id'],
        'job_version': job['version'], 'numbers': [t['number'] for t in targets],
        'slot_ids': [t['slot_id'] for t in targets], 'reason': '部分题面组件无法完整放入原版式，需要只修复这些题。'}}
