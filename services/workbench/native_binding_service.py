"""Explicit one-call bootstrap admission; never overwrites an existing native record."""
import copy
from services.api.repositories import PostgresJobRepository
from services.template_documents.jobs import ParseJobRepository, deadline_for_calls
from .repository import WorkbenchRepository
from .plan_resume_guard import digest


def request_native_binding(session_id, version, key, authorize_model, *, repository=None, revalidate_job_id=None):
    if (authorize_model is not True and not revalidate_job_id) or (revalidate_job_id and authorize_model is not False):
        raise ValueError('必须明确授权一次原生版式绑定调用')
    repo = repository or PostgresJobRepository()
    jobs = ParseJobRepository(repo)
    request_hash = digest([session_id, version, 'native-binding', True] if not revalidate_job_id
                          else [session_id, version, 'native-local-revalidation', revalidate_job_id])
    previous = jobs.find_request_key(key)
    if previous:
        if (previous.get('request_hash') != request_hash or not previous.get('native_bootstrap')
                or previous.get('workbench_session_id') != session_id):
            raise ValueError('Idempotency-Key冲突')
        return previous
    session = WorkbenchRepository(repo).get(session_id)
    if not session or session['version'] != version or session['exam_id'] == 'current':
        raise ValueError('工作会话版本已变化')
    state = session['state']
    structure = state.get('structure') or {}
    if not structure or state.get('native_template'):
        raise ValueError('缺少已完成结构，或已有原生版式；不能初次覆盖')
    from services.workbench.workflow_policy import workflow_busy
    if workflow_busy(state):
        raise ValueError('整卷流程执行中，不能初次绑定')
    template_id = structure['template_id']
    with repo.psycopg.connect(repo.dsn) as conn:
        row = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
                           'WHERE template_id=%s', (template_id,)).fetchone()
        draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s',
                             (session['exam_id'],)).fetchone()
    if not row or not row[1] or not row[1].get('complete') or row[1].get('errors'):
        raise ValueError('原件预处理或工作规格尚未就绪；没有调用模型')
    from .native_template_workflow import native_source
    import hashlib
    original_sha = hashlib.sha256(native_source(row[1])).hexdigest()
    job = jobs.new_job(template_id, key, request_hash, 1, source_revision=row[0],
        output_mode='structure_only', workbench_session_id=session_id, workbench_target_version=version)
    job.update(native_bootstrap=True, reconcile_auto_poll=False, max_calls=1, planned_calls=1,
        deadline_utc=deadline_for_calls(job['created_at'], 1),
        native_frozen_structure=copy.deepcopy(structure), native_frozen_draft=copy.deepcopy(draft[0]) if draft else None,
        native_frozen_workflow=copy.deepcopy(state.get('workflow')),
        frozen_spec_revision=(draft[0] if draft else {}).get('spec_revision'),
        frozen_plan_hash=((draft[0] if draft else {}).get('blueprint') or {}).get('plan_hash'),
        original_sha256=original_sha, native_source_bundle_hash=digest(row[1]),
        workbench_message_id='native-binding:' + key)
    if revalidate_job_id:
        from .native_local_revalidation import revalidation_source
        candidate, _ = revalidation_source(jobs.get(revalidate_job_id), job)
        job.update(native_local_revalidation=revalidate_job_id, max_calls=0, planned_calls=0,
            native_revalidation_candidate_sha256=digest(candidate))
    from .native_binding_jobs import admit_native_binding
    return admit_native_binding(repo, session, row, job)
