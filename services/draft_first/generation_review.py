"""Use the existing independent difficulty run for the additional response checks."""
from services.requirements.catalogue import digest
from .author_answer_spaces import AnswerabilityError, answerability_scope, response_evidence, verify_evidence
from .difficulty_plan import resolve_plan, review_input, verify_classifications


def generation_review(job, paper, assessment, *, reviewing):
    plan = resolve_plan(job, paper)
    if not plan:
        if job.get('answerability_review'):
            raise AnswerabilityError('本次试卷缺少可用于核对作答位置的独立复核')
        return {}
    review = review_input(job, paper, plan)
    if reviewing:
        # An already-submitted historical request cannot return new fields.
        submitted = job['difficulty_review_input']
        scope = submitted.get('answerability')
        if digest(submitted['document']) != digest(paper):
            raise AnswerabilityError('复核请求未绑定当前候选题面')
        response = ({'response_evidence': response_evidence(paper, scope, assessment, require_pass=True)}
                    if scope else {})
        evidence = verify_classifications(assessment, review['top_level_question_ids'], plan)
        return {**response, 'difficulty_evidence': {'paper_hash': digest(paper), 'assessments': evidence}}
    scope = answerability_scope(paper, job['input']['spec'], check_authored_spaces=True)
    if scope:
        review['answerability'] = scope
    return {'difficulty_review_input': review, 'difficulty_question_count': len(plan['slots'])}


def assert_generation_response_evidence(job, paper):
    evidence = job.get('response_evidence')
    if job.get('answerability_review') or evidence:
        scope = answerability_scope(paper, job['input']['spec'], check_authored_spaces=True)
        if scope:
            verify_evidence(paper, scope, evidence)
