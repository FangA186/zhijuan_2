"""Recover one public result from its completed native run without any model dispatch."""
from copy import deepcopy
from types import SimpleNamespace

from services.api.repositories import PostgresJobRepository
from services.api.student_recovery_guard import assert_completed_student_run
from services.api.job_attempts import generation_ref
from services.diagram_assets import materialize_public_candidate
from services.agent_runtime.validation.final_payload import decode_final_payload
from services.validators.diversity import public_summaries
from .generation_context import GenerationContext
from .question_service import QuestionService
from .student_generation import _input
from .student_generation_checks import validate_student
from .template_generation import frozen_template_context, reference_text_for_originality
from .template_constraints import validate_generation_slot
from .spec_validation import validate_spec


def recover_completed_student_slot(job_id, slot_id, run_id, *, repository=None, adapter=None):
    repo = repository or PostgresJobRepository()
    job = repo.get_by_job_id(job_id)
    if not job:
        raise ValueError('Recovery job missing')
    frozen = assert_completed_student_run(job, slot_id, run_id)
    if any(row['slot_id'] == slot_id for row in repo.results(job_id)):
        raise ValueError('Recovery result already exists')
    spec = deepcopy(job['spec_snapshot'])
    validate_spec(spec, require_scope_confirmation=True)
    from services.workbench.native_effective_slot import effective_native_slot
    slot = effective_native_slot(job, frozen, repo)
    slot.update(spec_revision=job['spec_revision'], plan_revision=job['revision'],
                question_revision_id=generation_ref(job_id, frozen))
    context = frozen_template_context(spec, job['plan_snapshot']['template_snapshot'])
    validate_generation_slot(context, slot)
    previous = [row['candidate']['public'] for row in repo.results(job_id)]
    references = reference_text_for_originality(spec)
    agent = adapter or QuestionService.get_adapter()
    local_id = f"q{slot['order']:02d}"
    ctx = GenerationContext(agent, spec, slot, local_id, job['exam_id'],
        {'author': generation_ref(job_id, frozen) + ':author'}, lambda _: None, lambda: False)
    ctx.same_paper = public_summaries(previous)
    request = SimpleNamespace(role='student_author', input_payload=_input(ctx), schema_name='student_candidate')
    native = agent.get_terminal(run_id)
    if native is None:
        raise ValueError('Recovery native run unavailable')
    if (native.get('run_id') != run_id or native.get('status') != 'completed'
            or native.get('completed') is not True or native.get('partial') is not False):
        raise ValueError('Recovery native run is not a complete matching result')
    candidate, error = decode_final_payload(request, native)
    if error or candidate is None:
        raise ValueError('Recovery output invalid under current student contract')
    candidate = materialize_public_candidate(candidate)
    validation = validate_student(candidate, slot, spec, local_id, previous, references)
    if validation['overall_status'] == 'FAIL' or any(c['status'] == 'FAIL' for c in validation['rule_checks']):
        raise ValueError('Recovery deterministic validation failed')
    return repo.complete_slot(job_id, slot_id, job['version'], candidate, validation,
                              recovery_run_id=run_id)
