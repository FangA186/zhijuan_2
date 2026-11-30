"""Bounded author → check → blind solve → reviewer → revision workflow."""
import copy

from services.api.store import store, store_for_exam
from services.diagram_assets import materialize_candidate
from services.agent_runtime.validation.schema_validator import validate_candidate as validate_shape
from services.validators import validate_candidate
from .generation_context import GenerationContext, GenerationFailure, author_input
from .question_review import blind_check, review_candidate, bind_review
from .spec_validation import validate_spec
from services.blueprint.topic_scope import GENERIC_TOPICS
from .template_generation import frozen_template_context, reference_text_for_originality
from .template_constraints import validate_generation_slot
from .listening_policy import (MAX_SCRIPT_TEXT, is_structured_script, listening_script_size,
    requires_listening_script, script_leaked_in_public)


def generate(service, local_id, exam_id='current', *, spec=None, slot=None, task_refs=None,
             run_event=lambda _: None, cancellation_requested=lambda: False, previous_questions=(),
             revision_request=None, generation_mode='full'):
    if generation_mode not in {'full', 'student_only'}:
        raise ValueError('Unsupported generation mode')
    if cancellation_requested():
        raise GenerationFailure('CANCELLED', 'Cancelled before generation')
    spec = copy.deepcopy(spec if spec is not None else (store if exam_id == "current" else store_for_exam(exam_id)).get_canonical_spec())
    if spec.get('generation_mode', 'full') != generation_mode:
        raise GenerationFailure('FAILED', 'GENERATION_MODE_SNAPSHOT_MISMATCH', phase='author')
    validate_spec(spec, require_scope_confirmation=True)
    if slot is None:
        raise ValueError('A frozen blueprint slot is required')
    if spec.get('provided_materials') and slot.get('kind') != 'material_group':
        raise GenerationFailure('FAILED', 'Provided materials must be generated with their shared-material group')
    if slot.get('material_id') and slot.get('kind') != 'material_group':
        raise GenerationFailure('FAILED', 'MATERIAL_SLOT_NOT_GROUP')
    try:
        template_context = frozen_template_context(spec, slot.get('template_snapshot'))
        validate_generation_slot(template_context, slot)
        reference_text = reference_text_for_originality(spec)
    except ValueError as exc:
        raise GenerationFailure('FAILED', f'TEMPLATE_CONTEXT_INVALID:{exc}') from exc
    if slot.get('target_topic') in GENERIC_TOPICS:
        raise GenerationFailure('FAILED', 'PLAN_TOPIC_UNRESOLVED', phase='author')
    slot = copy.deepcopy(slot)
    slot.pop('template_snapshot', None)
    base_revision = slot.setdefault('question_revision_id', f'{exam_id}:{local_id}')
    ctx = GenerationContext(service.get_adapter(), spec, slot, local_id, exam_id,
                            task_refs, run_event, cancellation_requested)
    from services.validators.diversity import public_summaries
    ctx.same_paper = public_summaries(previous_questions)
    if generation_mode == 'student_only':
        from .student_generation import generate_student
        return generate_student(ctx, reference_text, previous_questions, revision_request)
    feedback = copy.deepcopy(revision_request)
    for attempt in range(3):
        if attempt:
            ctx.reserve_repair()
            slot['question_revision_id'] = f'{base_revision}:repair:{attempt}'
        payload = author_input(spec, slot, local_id)
        payload['same_paper_questions'] = ctx.same_paper
        if feedback:
            payload['revision_request'] = feedback
        format_error = None
        try:
            candidate = ctx.run('author', payload, 'candidate')
        except GenerationFailure as exc:
            # Only a known completed run's rejected output is repairable. Never retry unknown execution.
            if exc.status != 'FAILED' or not str(exc).startswith('HERMES_OUTPUT_INVALID') or exc.payload is None:
                raise
            candidate, format_error = dict(exc.payload), str(exc)
        try:
            validate_shape(candidate)
        except ValueError as exc:
            format_error = format_error or str(getattr(exc, 'diagnostic_code', 'STRUCTURE_INVALID'))
        if not format_error and requires_listening_script(slot):
            script = candidate.get('private', {}).get('listening_script')
            if not is_structured_script(script):
                format_error = 'LISTENING_SCRIPT_REQUIRED'
            elif listening_script_size(script) > MAX_SCRIPT_TEXT:
                format_error = 'LISTENING_SCRIPT_TOO_LONG'
            elif script_leaked_in_public(script, candidate.get('public', {})):
                format_error = 'LISTENING_SCRIPT_PUBLIC_LEAK'
        elif not format_error and candidate.get('private', {}).get('listening_script') is not None:
            format_error = 'LISTENING_SCRIPT_NOT_ALLOWED'
        if not format_error:
            if candidate['public']['local_id'] != local_id:
                format_error = 'CANDIDATE_ID_MISMATCH'
            else:
                try:
                    candidate = materialize_candidate(candidate)
                except ValueError:
                    format_error = 'DIAGRAM_INVALID'
        validation = validate_candidate(candidate, slot, spec, materials=spec.get('provided_materials', []),
            previous_questions=previous_questions, reference_text=reference_text)
        ctx.checkpoint(candidate, validation)
        if not format_error and validation['overall_status'] != 'FAIL':
            report = blind_check(ctx, candidate)
            validation = validate_candidate(candidate, slot, spec, report, materials=spec.get('provided_materials', []),
                previous_questions=previous_questions, reference_text=reference_text)
        review = review_candidate(ctx, candidate, validation, format_error)
        ctx.checkpoint(candidate, validation, review)
        needs_repair = bool(format_error) or validation['overall_status'] == 'FAIL' or review['action'] == 'repair'
        if needs_repair and attempt < 2:
            feedback = {'previous_candidate': candidate, 'review': review, 'checks': validation,
                        'format_error': format_error, 'instruction': '修正定位的问题；保持题型、总分和课程范围，返回完整候选。'}
            if revision_request is not None:
                feedback['layout_revision_request'] = copy.deepcopy(revision_request)
            continue
        if format_error:
            raise GenerationFailure('FAILED', 'HERMES_OUTPUT_INVALID:REPAIR_EXHAUSTED', phase='author')
        validation = bind_review(validation, review)
        validation['item_id'] = local_id
        ctx.checkpoint(candidate, validation, review)
        return {'candidate': candidate, 'validation': validation, 'usage': ctx.usage}
