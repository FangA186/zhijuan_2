"""Advisory review contract and version-bound evidence; never grants approval."""
import hashlib
import json
import jsonschema

from services.api.settings import settings
from services.agent_runtime.validation.blind_runtime import BlindSolverRuntime
from services.agent_runtime.validation.comparator import compare_answers
from services.agent_runtime.validation.solver_output import valid_solver_steps
from .generation_context import GenerationFailure, final_group_design

from services.agent_runtime.validation.schema_validator import load_schema

REVIEW_SCHEMA = load_schema('question-review.schema.json')


def review_candidate(ctx, candidate, validation, format_error):
    review = ctx.run('reviewer', {'candidate': candidate, 'validation': validation,
        'teacher_requirements': ctx.spec.get('additional_prompt', ''),
        'format_error': format_error, 'spec': ctx.spec, 'slot': final_group_design(ctx.slot),
        'same_paper_questions': getattr(ctx, 'same_paper', []),
        'question_revision_id': ctx.slot['question_revision_id'],
        'candidate_schema': load_schema('candidate.schema.json'),
        'score_unit': 'score_x100为百分之一分；100=1分，200=2分。结构数值以受信校验为准；语义说明须换算实际分。',
        'output_schema': REVIEW_SCHEMA}, 'question_review')
    try:
        jsonschema.validate(review, REVIEW_SCHEMA)
        if review['question_revision_id'] != ctx.slot['question_revision_id']:
            raise ValueError('Stale reviewer revision')
    except (jsonschema.ValidationError, ValueError) as exc:
        raise GenerationFailure('FAILED', 'REVIEW_OUTPUT_INVALID', phase='reviewer') from exc
    return review


def blind_check(ctx, candidate):
    solver_question = candidate['public']
    script = candidate.get('private', {}).get('listening_script')
    from .listening_policy import (is_structured_script, listening_script_size,
        listening_script_transcript, requires_listening_script)
    listening = requires_listening_script(ctx.slot)
    transcript = listening_script_transcript(script) if script else ''
    if listening and not (is_structured_script(script) or isinstance(script, str)):
        raise GenerationFailure('FAILED', 'LISTENING_SCRIPT_REQUIRED', phase='solver')
    if listening and not transcript.strip():
        raise GenerationFailure('FAILED', 'LISTENING_SCRIPT_REQUIRED', phase='solver')
    if listening and listening_script_size(script) > 12000:
        raise GenerationFailure('FAILED', 'LISTENING_SCRIPT_TOO_LONG', phase='solver')
    if listening:
        import copy
        solver_question = copy.deepcopy(solver_question)
        solver_question['prompt'] = [{'type': 'text', 'text': '本题听力朗读稿（仅作求解材料）：\n' + transcript},
            *solver_question.get('prompt', [])]
    public = BlindSolverRuntime(ctx.adapter).prepare_blind_input(solver_question)
    solved = ctx.run('solver', {'public_question': public}, 'blind_solver')
    if not isinstance(solved.get('derived_answer'), str) or not isinstance(solved.get('selected_option_ids'), list):
        raise GenerationFailure('FAILED', 'Blind output has no structured answer', phase='solver')
    if any(not isinstance(option, str) for option in solved['selected_option_ids']):
        raise GenerationFailure('FAILED', 'Blind option IDs must be strings', phase='solver')
    if not valid_solver_steps(solved.get('steps', [])):
        raise GenerationFailure('FAILED', 'Blind output must contain only short verifiable steps', phase='solver')
    if public['kind'] != 'material_group':
        reference = next((a for a in candidate['private']['answers'] if a['local_question_id'] == ctx.local_id), {})
        accepted = reference.get('accepted_answers', [])
        return compare_answers(reference.get('answer_text') or (accepted[0].get('value', '') if accepted else ''),
            reference.get('correct_option_ids'), solved['derived_answer'], solved['selected_option_ids'],
            settings.deepseek_model_id, steps=solved.get('steps', [])).to_dict()

    try:
        answers = json.loads(solved['derived_answer'])['answers']
        by_id = {answer['local_question_id']: answer for answer in answers}
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise GenerationFailure('FAILED', 'BLIND_GROUP_OUTPUT_INVALID', phase='solver') from exc
    leaves = [child for child in public['children'] if child['kind'] != 'material_group']
    expected = {leaf['local_id'] for leaf in leaves}
    if len(by_id) != len(answers) or set(by_id) != expected:
        raise GenerationFailure('FAILED', 'BLIND_GROUP_ANSWERS_MISMATCH', phase='solver')
    reference_by_id = {answer['local_question_id']: answer for answer in candidate['private']['answers']}
    reports = []
    for leaf in leaves:
        answer = by_id[leaf['local_id']]
        if not isinstance(answer.get('derived_answer'), str) or not isinstance(answer.get('selected_option_ids'), list) or any(
                not isinstance(option, str) for option in answer['selected_option_ids']):
            raise GenerationFailure('FAILED', 'BLIND_GROUP_OUTPUT_INVALID', phase='solver')
        reference = reference_by_id[leaf['local_id']]
        accepted = reference.get('accepted_answers', [])
        reports.append(compare_answers(reference.get('answer_text') or
            (accepted[0].get('value', '') if accepted else ''), reference.get('correct_option_ids'),
            answer['derived_answer'], answer['selected_option_ids'], settings.deepseek_model_id,
            steps=solved.get('steps', [])).to_dict())
    matches = [report.get('match_reference') for report in reports]
    match = True if all(value is True for value in matches) else False if False in matches else None
    return {'solver_role': 'blind-solver', 'model_id': settings.deepseek_model_id,
            'is_same_model': True, 'match_reference': match,
            'children': [{'local_question_id': leaf['local_id'], 'match_reference': report['match_reference']}
                         for leaf, report in zip(leaves, reports, strict=True)]}


def bind_review(validation, review):
    validation['reviewer_report'] = review
    validation['rule_checks'].append({
        'rule_id': 'AGENT_REVIEW', 'check_code': 'AGENT_REVIEW', 'category': 'model_comparison',
        'name': 'AGENT_REVIEW', 'status': 'REVIEW', 'severity': 'info', 'manual_allowed': True,
        'evidence_type': 'model', 'content_hash': validation['content_hash'],
        'evidence_summary': review['summary'], 'checker_id': 'question-reviewer', 'checker_version': '1'})
    validation['evidence_hash'] = hashlib.sha256(json.dumps(
        {k: v for k, v in validation.items() if k != 'evidence_hash'},
        ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return validation
