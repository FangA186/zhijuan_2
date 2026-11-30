"""Add source-derived layout requirements to a job, never rewrite a completed plan."""
from .plan_resume_guard import digest


def make_native_overlay(session, spec, plan, bundle):
    if spec.get('generation_mode') != 'student_only' or not session['state'].get('native_template'):
        raise ValueError('NATIVE_OVERLAY_STUDENT_SOURCE_REQUIRED')
    from services.exam.template_generation import generation_template
    base = generation_template(spec, exam_id=session['exam_id'], include_native=False)
    if base != plan.get('template_snapshot'):
        raise ValueError('NATIVE_OVERLAY_BASE_TEMPLATE_CHANGED')
    def unbound(slot):
        if 'native_content_requirements' in slot:
            raise ValueError('NATIVE_OVERLAY_ALREADY_BOUND_PLAN')
        for child in slot.get('child_slots', []): unbound(child)
    for slot in plan['slots']: unbound(slot)
    from .plan_resume_guard import freeze_layout
    layout = freeze_layout(session, bundle, 'native')
    return {'schema_version': 1, 'base_template_hash': digest(base),
        'plan_hash': plan['plan_hash'], 'layout_hash': digest(layout)}


def validate_native_overlay(job, slot):
    overlay = job.get('native_layout_overlay')
    if overlay is None: return False
    if (not isinstance(overlay, dict) or set(overlay) != {
            'schema_version', 'base_template_hash', 'plan_hash', 'layout_hash'}
            or overlay['schema_version'] != 1 or job.get('generation_mode') != 'student_only'
            or job.get('spec_snapshot', {}).get('generation_mode') != 'student_only'
            or job.get('reference_layout_snapshot', {}).get('mode') != 'native'
            or not job.get('plan_resume_authorization', {}).get('authorize_generation') is True):
        raise ValueError('NATIVE_OVERLAY_AUTHORIZATION_INVALID')
    plan = job.get('plan_snapshot') or {}
    authorization = job['plan_resume_authorization']
    request_hash = digest([job.get('workbench_session_id'), authorization.get('session_version'),
        authorization.get('plan_job_id'), plan.get('plan_hash'), 'native', True])
    from services.api.store_state import ExamStoreState
    if (plan.get('canonical_spec') != job.get('spec_snapshot')
            or authorization.get('layout_mode') != 'native'
            or authorization.get('request_hash') != request_hash
            or overlay['plan_hash'] != ExamStoreState._plan_hash(plan)
            or job['plan_resume_authorization'].get('layout_sha256') != overlay['layout_hash']
            or overlay['plan_hash'] != plan.get('plan_hash')
            or overlay['layout_hash'] != digest(job['reference_layout_snapshot'])
            or overlay['base_template_hash'] != digest(plan.get('template_snapshot'))):
        raise ValueError('NATIVE_OVERLAY_SNAPSHOT_CHANGED')
    planned = next((s for s in plan.get('slots', []) if s['slot_id'] == slot.get('slot_id')), None)
    if planned is None or any(slot.get(k) != value for k, value in planned.items()):
        raise ValueError('NATIVE_OVERLAY_PLAN_SLOT_CHANGED')
    return True
