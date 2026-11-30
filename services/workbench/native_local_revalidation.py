"""Recompile a settled complete binding candidate without another provider call."""
from copy import deepcopy
from .plan_resume_guard import digest


def source_shape(structure):
    def question(q):
        return {k:q.get(k) for k in ('id','number_label','material_group_id')} | {
            'children':[question(c) for c in q.get('children',[])]}
    return {'template_id':structure.get('template_id'), 'sections':[
        {'id':s['id'],'questions':[question(q) for q in s['questions']]} for s in structure['sections']],
        'groups':[{k:g.get(k) for k in ('id','question_ids')} for g in structure.get('material_groups',[])]}


def revalidation_source(old, job):
    from .native_binding_retry import retry_feedback
    if (not old or old.get('workbench_session_id') != job['workbench_session_id']
            or old.get('template_id') != job['template_id']
            or old.get('source_revision') != job['source_revision']
            or old.get('original_sha256') != job['original_sha256']
            or source_shape(old['native_frozen_structure']) != source_shape(job['native_frozen_structure'])):
        raise ValueError('NATIVE_REVALIDATION_SOURCE_CHANGED')
    # Existing strict terminal/candidate/hash/usage guard applies to the old
    # frozen context, independently of the current score/type completion.
    feedback = retry_feedback(old, old)
    if feedback['kind'] != 'trusted_rejected_candidate':
        raise ValueError('NATIVE_REVALIDATION_COMPLETE_CANDIDATE_REQUIRED')
    if not old.get('source_normalization'):
        raise ValueError('NATIVE_REVALIDATION_EQUIVALENCE_REQUIRED')
    return deepcopy(old['native_candidate']), deepcopy(old['source_normalization'])


def run_local_revalidation(jobs, job):
    from .native_binding_worker import update, fail
    from .native_binding_jobs import check_native_binding, save_native_binding
    from .native_binding_compile import compile_initial_binding
    try:
        old = jobs.get(job['native_local_revalidation'])
        candidate, normalization = revalidation_source(old, job)
        if digest(candidate) != job['native_revalidation_candidate_sha256']:
            raise ValueError('NATIVE_REVALIDATION_CANDIDATE_CHANGED')
        bundle = check_native_binding(jobs.jobs, job)
        from .native_option_atlas_binding import prepare_candidate_atlases
        candidate, normalization = prepare_candidate_atlases(bundle, job['native_frozen_structure'], candidate, normalization)
        job = update(jobs, job['job_id'], stage='applying', source_normalization=normalization)
        record = compile_initial_binding(bundle, job['native_frozen_structure'], candidate,
                                         normalization=normalization)
        save_native_binding(jobs.jobs, job, record)
        return jobs.get(job['job_id'])
    except Exception as exc:
        code = str(exc)
        return fail(jobs, job['job_id'], status='FAILED', stage='failed',
            error_code='NATIVE_LOCAL_REVALIDATION_FAILED',
            native_local_diagnostic=code if code.startswith('NATIVE_') and len(code)<200 else type(exc).__name__)
