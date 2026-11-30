"""Teacher-authorized new semantic attempt, never replaying the prior run."""
import copy
import hashlib
import json

from .repository import WorkbenchRepository
from .native_template_workflow import freeze_native
from .semantic_rebind import semantic_deadline
from .semantic_retry_evidence import native_failure_evidence
from services.template_documents.jobs import ParseJobRepository
from services.template_documents.repository import TemplateDocumentRepository


def request_semantic_retry(session_id, version, key, previous_job_id, authorize_new_call, *, repository=None, runtime=None):
    if authorize_new_call is not True:
        raise ValueError('必须明确授权新的模型调用')
    jobs = ParseJobRepository(repository)
    request_hash = hashlib.sha256(json.dumps([session_id, version, 'semantic-rebind-retry',
                                             previous_job_id, True]).encode()).hexdigest()
    prior = jobs.find_request_key(key)
    if prior:
        if prior.get('request_hash') != request_hash:
            raise ValueError('Idempotency-Key 冲突')
        return prior
    session = WorkbenchRepository(jobs.jobs).get(session_id)
    previous = jobs.get(previous_job_id)
    if not session or session['version'] != version or not previous:
        raise ValueError('会话版本或旧任务已变化')
    state = session['state']
    structure, native = state.get('structure'), state.get('native_template')
    if (not structure or not native or (state.get('task') or {}).get('id') != previous_job_id
            or previous.get('template_id') != structure['template_id']
            or previous.get('workbench_session_version') != version):
        raise ValueError('当前原件、会话或任务已变化')
    templates = TemplateDocumentRepository(jobs.jobs)
    bundle = templates.get_source_bundle(structure['template_id'])
    revision = templates.get_source_revision(structure['template_id'])
    if (not bundle or not bundle.get('complete') or bundle.get('errors')
            or revision != previous.get('source_revision')
            or freeze_native(native, structure, bundle) != previous.get('semantic_frozen')):
        raise ValueError('原件或语义冻结绑定已变化')
    from .semantic_rebind_runtime import TemplateSemanticRebindRuntime
    agent = runtime or TemplateSemanticRebindRuntime()
    agent.require_isolated_profile()
    evidence = native_failure_evidence(previous, session_id, bundle, agent)
    job = jobs.new_job(structure['template_id'], key, request_hash, 1, source_revision=revision,
        output_mode='structure_only', workbench_session_id=session_id, workbench_target_version=version)
    job.update(semantic_rebind=True, semantic_original_structure=copy.deepcopy(structure),
        semantic_original_native=copy.deepcopy(native), semantic_frozen=copy.deepcopy(previous['semantic_frozen']),
        max_calls=1, planned_calls=1, deadline_utc=semantic_deadline(job['created_at']),
        workbench_message_id='semantic-rebind-retry:' + key, supersedes_job_id=previous_job_id,
        semantic_retry_authorization={'authorize_new_call': True, 'previous_job_id': previous_job_id,
                                      'session_version': version, 'model_id': evidence['model'], 'created_at': job['created_at']})
    from .semantic_retry_repository import admit_semantic_retry
    return admit_semantic_retry(jobs, job, previous, state, evidence)
