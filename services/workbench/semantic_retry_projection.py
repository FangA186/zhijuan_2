"""Read-only retry eligibility; a pending native run never presents a retry action."""
from .semantic_retry_evidence import retry_candidate, native_failure_evidence
from .native_template_workflow import freeze_native
from services.template_documents.repository import TemplateDocumentRepository


def semantic_retry_projection(data, job, *, jobs=None, runtime=None):
    if not job or job.get('semantic_rebind') is not True:
        return None
    value = {'eligible': False, 'previous_job_id': job.get('job_id'),
             'reason': '仅已明确失败且无输出的旧运行可放弃业务结果；费用继续待核对。'}
    state = data['state']
    if (not retry_candidate(job, data['session_id']) or data['version'] != job.get('workbench_session_version')
            or (state.get('task') or {}).get('id') != job.get('job_id')):
        return value
    try:
        templates = TemplateDocumentRepository(jobs)
        bundle = templates.get_source_bundle(job['template_id'])
        if (not bundle or not bundle.get('complete') or bundle.get('errors')
                or templates.get_source_revision(job['template_id']) != job.get('source_revision')
                or freeze_native(state['native_template'], state['structure'], bundle) != job.get('semantic_frozen')):
            return value
        from .semantic_rebind_runtime import TemplateSemanticRebindRuntime
        agent = runtime or TemplateSemanticRebindRuntime()
        agent.require_isolated_profile()
        native_failure_evidence(job, data['session_id'], bundle, agent)
    except Exception:
        return value
    return {**value, 'eligible': True, 'reason': '旧运行已明确失败；可显式授权独立新调用，旧费用仍待核对。'}
