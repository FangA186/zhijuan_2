"""Pure identity guards for continuing a completed plan without planning again."""
import hashlib
import json
from services.api.store_state import ExamStoreState
from services.exam.generation_mode import generation_mode, validate_job_mode


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(',', ':')).encode()).hexdigest()


def validate_plan(session, draft, planning, plan_job_id, plan_hash):
    workflow = session['state'].get('workflow') or {}
    spec, plan = draft.get('spec') or {}, draft.get('blueprint') or {}
    result = (planning or {}).get('result') or {}
    reference = spec.get('confirmed_template') or {}
    selected = draft.get('template_selection') or {}
    axes = ('template_id', 'template_version', 'structure_version', 'confirmation_id', 'target_region')
    if (not planning or planning.get('status') != 'COMPLETED'
            or planning.get('job_kind') != 'planning' or planning.get('job_id') != plan_job_id
            or planning.get('target_exam_id') != session['exam_id']
            or workflow.get('plan_id') != plan_job_id or workflow.get('confirmed_template') is None):
        raise ValueError('已完成规划与当前会话不一致')
    if (not plan.get('confirmed') or not plan.get('slots') or plan.get('plan_hash') != plan_hash
            or result.get('plan_hash') != plan_hash
            or result.get('plan_id') != plan.get('plan_id')
            or result.get('canonical_spec') != spec or result.get('slots') != plan.get('slots')
            or ExamStoreState._plan_hash(result) != plan_hash
            or plan_hash != ExamStoreState._plan_hash(plan)
            or planning.get('spec_snapshot') != spec or plan.get('canonical_spec') != spec
            or any(value != draft.get('spec_revision') for value in
                (plan.get('spec_revision'), planning.get('spec_revision'),
                 workflow.get('authorized_spec_revision'), workflow.get('spec_revision')))):
        raise ValueError('规划、规格版本或内容已变化；未重新规划')
    if (not reference or any(selected.get(k) != reference.get(k) for k in axes)
            or any(workflow['confirmed_template'].get(k) != reference.get(k) for k in axes)
            or (plan.get('template_snapshot') or {}).get('confirmed_template') != reference
            or generation_mode(spec) != generation_mode(workflow)
            or validate_job_mode(planning) != generation_mode(spec)):
        raise ValueError('模板确认或出卷模式已变化；不能复用规划')
    return spec, plan


def freeze_layout(session, bundle, mode):
    if not bundle.get('complete') or bundle.get('errors'):
        raise ValueError('原件预处理未确认完整，不能生成')
    state = session['state']
    structure = state.get('structure') or {}
    if mode == 'native':
        from .native_template_workflow import freeze_native
        if not state.get('native_template'):
            raise ValueError('原生版式尚未就绪；没有创建出题任务')
        from services.reference_layout.fidelity_policy import DEFAULT
        return {**freeze_native(state['native_template'], structure, bundle), 'fidelity_policy': DEFAULT}
    if mode == 'reference':
        if state.get('pdf_component_template'):
            from .pdf_component_workflow import freeze_pdf_components
            return freeze_pdf_components(state,bundle)
        from .layout_workflow import freeze_layout_snapshot
        record = state.get('reference_layout') or {}
        if (record.get('template_id') != structure.get('template_id')
                or not record.get('source_sha256')
                or record['source_sha256'] != (bundle.get('reference_layout') or {}).get('source_sha256')):
            raise ValueError('原版式与当前原件身份不一致')
        return freeze_layout_snapshot(record, structure)
    raise ValueError('只支持已验证的原版式，不能切换普通排版')
