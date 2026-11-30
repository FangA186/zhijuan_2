"""Trusted diagnostics for an unaccepted, completed repair candidate; never authority."""
from copy import deepcopy


def previous_candidate_feedback(original, candidate, plan, bundle):
    from .native_template_workflow import compile_proposal
    from .structure_repair import validate_repair
    from .structure_repair_shape import shape_diagnostics
    if (candidate.get('template_id') != original['template_id']
            or candidate.get('version') != original['version']):
        raise ValueError('已结束修复结果的模板身份不一致')
    try:
        validate_repair(original, candidate, plan, bundle)
    except ValueError as exc:
        if str(exc) != 'NATIVE_REPAIR_PUBLIC_SHAPE_NOT_CLOSED':
            return None
    else:
        return None
    record = compile_proposal(bundle, candidate, candidate['native_binding_proposal'])
    diagnostics = shape_diagnostics(record)
    owners = sorted({selector.partition('/')[0] for key in ('missing_atoms', 'extra_atoms')
        for selector in diagnostics[key]})
    if not owners or not set(owners) <= set(plan.get('shape_repair_owners', [])):
        return None
    return {'accepted': False, 'validation_code': 'NATIVE_REPAIR_PUBLIC_SHAPE_NOT_CLOSED',
        'candidate': deepcopy(candidate), 'owners': owners, **diagnostics,
        'required_action': 'For each listed owner, map ALL retained table text parts to contiguous '
            'flat prompt text selectors starting at prompt/0; preserve existing Word table containers. '
            'Alternatively provide complete public atom coverage with no missing or extra atoms. '
            'Retain previously valid scoped image/section edits only if they still pass every frozen-original guard.'}


def attach_previous_candidate(job, original, candidate, plan, bundle):
    feedback = previous_candidate_feedback(original, candidate, plan, bundle)
    if feedback:
        job['repair_previous_feedback'] = feedback
