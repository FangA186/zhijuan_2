"""Pure builders for a source-proven choice-kind generation revision.

No database access here: callers pass frozen session/job snapshots and get back
the identities that must be committed together by CAS. The confirmed template
identity is intentionally unchanged so the existing confirmation record still
authorizes rendering; only the plan revision and structure version move.
"""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

from services.api.store_state import ExamStoreState
from services.exam.template_structure import safe_template_structure
from .plan_resume_guard import digest
from .source_choice_revision import corrected_plan
from .template_binding import project_structure

# Never carry a previous run's usage, failures or retry history into a new job.
_FRESH = {'job_id', 'revision', 'status', 'version', 'total_slots', 'completed_slots', 'tokens_used',
          'tokens_used_known', 'estimated_cost_cny', 'usage_status', 'started_at', 'updated_at', 'error',
          'error_code', 'slots', 'logs', 'activity', 'activity_seq', 'run_refs', 'spec_snapshot',
          'plan_snapshot', 'reference_layout_snapshot', 'source_choice_revision',
          'failed_generation_retries', 'plan_resume_authorization', 'preflight_recoveries',
          'native_shape_repairs', 'abandoned_generation_attempts', 'budget_snapshot'}


def apply_slot_brief(plan, brief):
    """Allow one material-group brief/objective correction; every other field stays frozen."""
    if brief is None:
        return plan
    allowed = {'slot_id', 'design_brief', 'objective'}
    if not isinstance(brief, dict) or set(brief) - allowed:
        raise ValueError('计划说明修订字段无效')
    slot_id = brief.get('slot_id')
    target = next((slot for slot in plan['slots'] if slot['slot_id'] == slot_id), None)
    if target is None or not target.get('child_slots') or target.get('kind') != 'material_group':
        raise ValueError('只能修订共享材料组的计划说明')
    for field, limit in (('design_brief', 2000), ('objective', 500)):
        value = brief.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f'{field} 必须为1..{limit}字符')
        target[field] = value.strip()
    return plan


def revision_plan(job, structure, proof, brief=None):
    """Freeze the corrected plan while keeping the full, upload-sourced template snapshot.

    The snapshot must stay in generation shape (`source_kind`, `curriculum`,
    `template_slot_id` items); replacing it with the slim confirmation record
    makes every authoring slot fail template validation.
    """
    projected, _ = project_structure(structure)
    template_snapshot = {**deepcopy(job['plan_snapshot']['template_snapshot']),
                         'structure': safe_template_structure(projected)}
    plan = corrected_plan(job['plan_snapshot'], job['spec_snapshot'], template_snapshot,
                          job['spec_revision'], proof)
    apply_slot_brief(plan, brief)
    plan['plan_hash'] = ExamStoreState._plan_hash(plan)
    return plan


def validate_preconditions(session, job):
    """Only the current, completed, non-stale PDF-component generation job may be revised."""
    state = session.get('state') or {}
    workflow = state.get('workflow') or {}
    frozen = job.get('reference_layout_snapshot') or {}
    if job.get('workbench_session_id') != session.get('session_id') or job.get('exam_id') != session.get('exam_id'):
        raise ValueError('生成任务不属于当前会话')
    if job.get('status') != 'COMPLETED':
        raise ValueError('仅已完成的学生卷任务可升版')
    if (workflow.get('generation_job_id') != job.get('job_id')
            or (state.get('task') or {}).get('id') != job.get('job_id')):
        raise ValueError('当前会话已不是该生成任务')
    if frozen.get('mode') != 'pdf_components':
        raise ValueError('仅 PDF 组件版式任务支持该升版')
    if (state.get('structure') or {}).get('version') != frozen.get('structure_version'):
        raise ValueError('会话结构版本与冻结任务不一致')
    record = state.get('pdf_component_template') or {}
    if record.get('status') != 'DRAFT_ONLY_READY' or record.get('binding', {}).get('digest') != frozen.get('component_digest'):
        raise ValueError('PDF 组件绑定已失效')


def build_revision_job(old_job, plan, frozen, session_id, proof, key, version, brief=None):
    """A fresh job identity: old usage, run refs, errors and results are not carried over."""
    now = datetime.now(timezone.utc).isoformat()
    job = {k: deepcopy(v) for k, v in old_job.items() if k not in _FRESH}
    job.update(job_id=str(uuid4()), revision=plan['revision'], status='QUEUED', version=1,
               total_slots=len(plan['slots']), completed_slots=0, tokens_used=None,
               tokens_used_known=False, estimated_cost_cny=None, usage_status='UNKNOWN',
               started_at=None, updated_at=now, error=None, error_code=None,
               slots=[{**deepcopy(slot), 'status': 'PENDING'} for slot in plan['slots']],
               logs=[], activity=[], activity_seq=0, run_refs={},
               spec_snapshot=deepcopy(old_job['spec_snapshot']),
               plan_snapshot=deepcopy(plan), reference_layout_snapshot=deepcopy(frozen),
               workbench_session_id=session_id,
               source_choice_revision={'request_key': key, 'previous_job_id': old_job['job_id'],
                   'previous_job_version': old_job['version'],
                   'request_hash': digest([session_id, version, old_job['job_id'], plan['plan_hash'], brief, True]),
                   'brief': deepcopy(brief), 'proof': deepcopy(proof), 'created_at': now})
    return job
