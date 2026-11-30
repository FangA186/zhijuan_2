"""Independent teacher-safe stage projections; no stage grants generation approval."""


def processing_stages(state, job=None, runtime=None):
    job = job or {}
    structure = state.get('structure') or {}
    current = bool(structure) and (not job.get('template_id')
        or job['template_id'] == structure.get('template_id'))
    structure_status = 'VALIDATED' if current else 'PENDING'
    if not current and job.get('status') == 'FAILED':
        structure_status = 'FAILED'
    binding = state.get('structure_binding_stage') or {}
    if (binding.get('template_id'), binding.get('structure_version')) != (
            structure.get('template_id'), structure.get('version')):
        binding = {}
    binding_status = binding.get('status', 'PENDING') if current else 'PENDING'
    if current and state.get('native_template'):
        binding_status = 'VALIDATED'
    layout = state.get('reference_layout') or {}
    if current and layout.get('template_id') == structure.get('template_id'):
        if layout.get('status') == 'LOCKED' and layout.get('structure_version') == structure.get('version'):
            binding_status = 'VALIDATED'
        elif not state.get('native_template') and layout.get('job_status') == 'FAILED':
            binding_status = 'FAILED'
        elif not state.get('native_template') and layout.get('status') == 'REVIEW_REQUIRED':
            binding_status = 'NEEDS_REVIEW'
    if job.get('native_bootstrap') or job.get('semantic_rebind'):
        binding_status = {'FAILED': 'FAILED', 'RECONCILING': 'UNKNOWN',
            'RUNNING': 'RUNNING', 'QUEUED': 'PENDING'}.get(job.get('status'), binding_status)
    from .pdf_component_projection import pdf_component_projection
    if current and pdf_component_projection(state):binding_status='VALIDATED'
    if binding_status not in {'PENDING', 'VALIDATED', 'FAILED', 'UNSUPPORTED', 'UNKNOWN', 'RUNNING', 'NEEDS_REVIEW'}:
        binding_status = 'PENDING'
    workflow = state.get('workflow') or {}
    confirmed = workflow.get('confirmed_template') or {}
    confirmation = 'CONFIRMED' if (current and confirmed.get('template_id') == structure.get('template_id')
        and confirmed.get('confirmation_id') and workflow.get('spec_revision') is not None) else 'NEEDS_CONFIRMATION' if current else 'PENDING'
    has_run = any(isinstance(job.get(key), str) and job[key].startswith('run_')
                  for key in ('run_id', 'hermes_run_id')) or bool(job.get('run_ids'))
    references = job.get('run_refs')
    references = references if isinstance(references, dict) else {}
    has_run = has_run or any(isinstance(run, dict) and isinstance(run.get('run_id'), str)
        and run['run_id'].startswith('run_') for roles in references.values()
        if isinstance(roles, dict) for run in roles.values())
    upstream = 'UNKNOWN' if job.get('status') == 'RECONCILING' else (
        'TERMINATED' if job.get('native_upstream_error_code') == 'HERMES_RECONCILED_TERMINAL' else
        'COMPLETED' if job.get('hermes_native_status') == 'completed' else
        'COMPLETED' if has_run and job.get('status') == 'COMPLETED' else
        'RUNNING' if has_run and job.get('status') == 'RUNNING' else
        'UNKNOWN' if has_run and job.get('status') == 'FAILED' else 'NOT_STARTED')
    if runtime and runtime.get('ready') is False and job.get('status') in {'RUNNING', 'RECONCILING'}:
        upstream = 'UNKNOWN'
        if job.get('native_bootstrap') or job.get('semantic_rebind'):
            binding_status = 'UNKNOWN'
    return {'structure': {'status': structure_status, 'retained': bool(structure),
                         'version': structure.get('version')},
            'binding': {'status': binding_status},
            'confirmation': {'status': confirmation}, 'upstream': {'status': upstream}}


def stage_guidance(guidance, stages, job):
    if not guidance or stages['structure']['status'] != 'VALIDATED':
        return guidance
    if guidance.get('status_label', '').startswith('后台'):
        return guidance
    status = stages['binding']['status']
    if status in {'FAILED', 'UNKNOWN'}:
        return {**guidance, 'status_label': '结构已保存 · 版式待核对'}
    if (job or {}).get('native_bootstrap') and status in {'RUNNING', 'PENDING'}:
        return {**guidance, 'status_label': '结构已保存 · 版式绑定中'}
    return guidance
