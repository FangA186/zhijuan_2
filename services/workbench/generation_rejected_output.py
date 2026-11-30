"""GET-result business rejection proof, without dispatching or adopting any candidate."""
from types import SimpleNamespace
from services.api.job_attempts import generation_ref
from services.agent_runtime.validation.final_payload import decode_final_payload
from services.diagram_assets import materialize_public_candidate
from services.validators.diversity import public_summaries
from services.exam.student_generation import _input
from services.exam.student_generation_checks import validate_student
from services.exam.student_generation_diagnostics import public_generation_error
from services.exam.template_generation import reference_text_for_originality
from .native_effective_slot import effective_native_slot
from .plan_resume_guard import digest


def rejected_output_proof(job, slot, native, repo):
    effective = effective_native_slot(job, slot, repo)
    effective.update(spec_revision=job['spec_revision'], plan_revision=job['revision'],
        question_revision_id=generation_ref(job['job_id'], slot))
    local_id = f"q{slot['order']:02d}"
    previous = [r['candidate']['public'] for r in repo.results(job['job_id'])]
    request = SimpleNamespace(role='student_author', schema_name='student_candidate', input_payload=_input(
        SimpleNamespace(slot=effective, spec=job['spec_snapshot'], local_id=local_id,
                        same_paper=public_summaries(previous))))
    candidate, error = decode_final_payload(request, native)
    codes = [error] if error else []
    if not error:
        try: candidate = materialize_public_candidate(candidate)
        except ValueError as exc: codes = [public_generation_error(exc)]
    if not codes:
        validation = validate_student(candidate, effective, job['spec_snapshot'], local_id, previous,
                                      reference_text_for_originality(job['spec_snapshot']))
        codes = [c['check_code'] for c in validation['rule_checks'] if c['status'] == 'FAIL']
    if not codes:
        raise ValueError('原完整结果已可通过检查，请恢复原结果，不能重新调用')
    return {'provider_result': 'COMPLETED_OUTPUT_REJECTED', 'rejection_codes': codes,
            'rejected_output_sha256': digest(native.get('output')), 'rejection_digest': digest(codes)}
