"""One bounded repair of a completed parser response; never replay unknown work."""
import copy
import hashlib
import json

from services.template_documents.jobs import ParseJobRepository, deadline_for_calls
from services.template_documents.repository import TemplateDocumentRepository
from .repository import WorkbenchRepository
from .structures import validate_structure
from services.reference_layout.native_selectors import flatten_selectors


def repair_eligibility(job):
    from .structure_repair_policy import repair_allowed
    job = job or {}
    used = job.get('repair_attempt', 0)
    remaining = type(used) is int and used >= 0 and repair_allowed(job, used + 1)
    known_error = job.get('error')
    supported_error = not known_error or known_error in {
        'NATIVE_QUESTION_COVERAGE_INCOMPLETE', 'NATIVE_IMAGE_BINDING_REQUIRED'}
    eligible = (job.get('status') == 'FAILED' and job.get('output_mode') == 'structure_only'
        and job.get('hermes_native_status') == 'completed' and bool(job.get('hermes_run_id'))
        and remaining and not job.get('stop_requested') and supported_error
        and job.get('hermes_output_valid') is not False and not job.get('native_bootstrap'))
    return {'eligible': eligible, 'reason': '仅修复已完成模型结果的局部绑定；提交时重新核验' if eligible
        else '仅当前已结束且未修复过的结构解析任务可申请一次绑定修复',
        'parent_job_id': job.get('job_id'), 'attempted': bool(used),
        'repeat_authorized': repair_allowed(job, 2)}


def repair_plan(original, bundle):
    """Latest trusted validators establish eligibility; no semantic rewriting."""
    from .native_template_workflow import compile_proposal, native_source, question_slots
    from .native_proposal import internal_proposal, strict_proposal
    validate_structure(original)
    if not original.get('native_binding_proposal'): raise ValueError('缺少原生绑定提案')
    try: compile_proposal(bundle, original, original['native_binding_proposal'])
    except ValueError as exc:
        if str(exc) not in {'NATIVE_QUESTION_COVERAGE_INCOMPLETE', 'NATIVE_IMAGE_BINDING_REQUIRED'}: raise ValueError('该错误不允许局部绑定修复') from exc
    else: raise ValueError('原结果已通过，不允许新增模型调用')
    proposal = internal_proposal(strict_proposal(original['native_binding_proposal']))
    from services.reference_layout.native_manifest import compile_native_manifest, validate_manifest
    from .native_asset_semantics import validate_asset_semantics
    from .structure_repair_scope import image_stem_scope, missing_section_anchor
    from .structure_repair_images import preflight_bindings
    image_scope = image_stem_scope(native_source(bundle), original, proposal)
    from .structure_repair_composite import composite_scope, preflight_composites
    composites = composite_scope(native_source(bundle), original, proposal)
    section_anchor = missing_section_anchor(native_source(bundle), proposal)
    bindings = preflight_composites(preflight_bindings(proposal['bindings'], image_scope), composites)
    manifest = compile_native_manifest(native_source(bundle), original, bindings,
        student_section_id=proposal.get('student_section_id') or section_anchor)
    validate_manifest(native_source(bundle), original, manifest)
    validate_asset_semantics(proposal.get('asset_semantics', {}), proposal['bindings'], question_slots(original))
    slots = question_slots(original)
    owners = {s.partition('/')[0] for b in proposal['bindings']
        for s in flatten_selectors(b['selectors']) + list(b['images'].values())}
    missing = {owner for owner, slot in slots.items() if ':slot:' in slot} - owners
    parents = {}
    def walk(question, parent=None):
        if parent: parents[question['id']] = parent
        for child in question.get('children', []): walk(child, question['id'])
    for section in original['sections']:
        for question in section['questions']: walk(question)
    allowed = set(missing)
    for owner in missing:
        while owner in parents:
            owner = parents[owner]; allowed.add(owner)
    from .structure_repair_shape import shape_repair_owners
    shape_owners = shape_repair_owners(proposal['bindings'])
    allowed.update(shape_owners)
    allowed.update(fact['owner'] for fact in composites.values())
    allowed.update(fact['owner'] for fact in image_scope.values())
    owner_targets = {owner: [owner] for owner in allowed}
    for leaf in missing:
        family, owner = {leaf}, leaf
        while owner in parents:
            owner = parents[owner]; family.add(owner)
        for member in family:
            owner_targets[member] = sorted(set(owner_targets.get(member, [])) | family)
    # Share only the common missing-owner ancestry family, never unrelated repairs.
    for owner in list(owner_targets):
        if owner in parents:
            owner_targets[owner] = sorted(set(owner_targets[owner]) |
                {target for parent in owner_targets[owner] for target in owner_targets.get(parent, [])})
    editable = [b['paragraph_id'] for b in proposal['bindings'] if b['action'] == 'replace'
        and any(s.partition('/')[0] in allowed for s in flatten_selectors(b['selectors']))]
    if not (missing or image_scope) or not editable: raise ValueError('不存在可安全限定的修复范围')
    from .structure_repair_shape import validate_shape_closure
    unaffected = copy.deepcopy(manifest)
    for entry in unaffected['entries']:
        entry['selectors'] = [value for value in flatten_selectors(entry['selectors'])
            if value.partition('/')[0] not in allowed]
        entry['images'] = {rid: value for rid, value in entry['images'].items()
            if value.partition('/')[0] not in allowed}
    validate_shape_closure({'manifest': unaffected, 'question_slots': slots,
        'asset_semantics': proposal.get('asset_semantics', {})})
    return {'missing_owners': sorted(missing), 'allowed_owners': sorted(allowed),
        'owner_targets': owner_targets, 'composite_repairs': composites, 'shape_repair_owners': shape_owners, 'editable_paragraph_ids': editable, 'image_stem_repairs': image_scope, 'student_section_anchor_repair': section_anchor, 'source_sha256': hashlib.sha256(native_source(bundle)).hexdigest()}


def validate_repair(original, repaired, plan, bundle):
    from .native_template_workflow import compile_proposal
    from .native_proposal import strict_proposal
    validate_structure(repaired)
    if not isinstance(repaired.get('native_binding_proposal'), dict):
        raise ValueError('修复结果缺少原生绑定提案')
    from .structure_repair_observations import validate_observations
    validate_observations(original, repaired, plan)
    def frozen(value): return {k: v for k, v in value.items() if k not in {'native_binding_proposal', 'unresolved'}}
    if frozen(original) != frozen(repaired): raise ValueError('修复不得改变原结构字段')
    before = strict_proposal(original['native_binding_proposal'])
    after = strict_proposal(repaired['native_binding_proposal'])
    from .structure_repair_images import validate_image_delta
    validate_image_delta(before, after, plan.get('image_stem_repairs', {}))
    from .structure_repair_composite import validate_composite_delta
    validate_composite_delta(before, after, plan.get('composite_repairs', {}))
    anchor = plan.get('student_section_anchor_repair')
    if anchor:
        if after.get('student_section_id') != anchor: raise ValueError('修复必须引用唯一学生分节锚点')
        before['student_section_id'] = anchor
    old_entries, new_entries = before.pop('bindings'), after.pop('bindings')
    if before != after or len(old_entries) != len(new_entries): raise ValueError('修复不得改变来源或资产语义')
    for old, new in zip(old_entries, new_entries):
        if old['paragraph_id'] not in plan['editable_paragraph_ids']:
            if old != new: raise ValueError('修复超出允许段落')
            continue
        old_fixed = {k: v for k, v in old.items() if k != 'selectors'}
        new_fixed = {k: v for k, v in new.items() if k != 'selectors'}
        if old_fixed != new_fixed or len(old['selectors']) != len(new['selectors']):
            raise ValueError('不得改变段落动作、答题空白、图像或原有文本部件数量')
        for previous, selector in zip(old['selectors'], new['selectors']):
            if previous == selector: continue
            if (not isinstance(previous, str) or not isinstance(selector, str)
                    or not previous or not selector or previous.partition('/')[0] not in plan['allowed_owners']
                    or selector.partition('/')[0] not in plan['owner_targets'].get(previous.partition('/')[0], [])):
                raise ValueError('修复超出允许题目归属')
    record = compile_proposal(bundle, repaired, repaired['native_binding_proposal'])
    from .structure_repair_shape import validate_shape_closure
    validate_shape_closure(record)
    return record


def request_repair(session_id, version, key, *, repository=None, runtime=None):
    from .structure_runtime import TemplateStructureRuntime
    from .structure_repair_admission import admit_repair
    jobs = ParseJobRepository(repository)
    digest = hashlib.sha256(json.dumps([session_id, version, 'structure-repair']).encode()).hexdigest()
    prior = jobs.find_request_key(key)
    if prior:
        if prior.get('request_hash') != digest: raise ValueError('Idempotency-Key 已用于其他请求')
        return prior
    session = WorkbenchRepository(jobs.jobs).get(session_id)
    if not session or session['version'] != version: raise ValueError('会话不存在或版本已变化')
    parent = jobs.get((session.get('state', {}).get('task') or {}).get('id'))
    if not repair_eligibility(parent)['eligible'] or parent.get('workbench_session_id') != session_id:
        raise ValueError('当前任务不允许局部绑定修复')
    templates = TemplateDocumentRepository(jobs.jobs)
    if templates.get_source_revision(parent['template_id']) != parent['source_revision']:
        raise ValueError('原件版本已变化')
    bundle = templates.get_source_bundle(parent['template_id'])
    if not bundle or not bundle.get('complete') or bundle.get('errors'): raise ValueError('原件不完整')
    agent = runtime or TemplateStructureRuntime()
    agent.require_isolated_profile()
    state = agent.adapter.get_terminal(parent['hermes_run_id'])
    if not isinstance(state, dict): raise ValueError('原模型结果GET未成功；禁止新增调用')
    if (state.get('run_id') != parent['hermes_run_id'] or state.get('status') != 'completed'
            or state.get('completed') is not True or state.get('partial')):
        raise ValueError('原模型运行未确认终态，禁止重发')
    from services.agent_runtime.validation.final_payload import decode_final_payload
    completed_output, output_error = decode_final_payload(agent._request(parent, bundle), state)
    if output_error: raise ValueError('已结束模型输出合同无效')
    if completed_output.get('template_id') != parent['template_id']:
        raise ValueError('已结束修复结果的模板身份不一致')
    original = (copy.deepcopy(parent['repair_original_structure']) if parent.get('repair_attempt')
        else completed_output)
    if original.get('template_id') != parent['template_id'] or original.get('version') != 1:
        raise ValueError('原结果模板身份不一致')
    plan = repair_plan(original, bundle)
    job = jobs.new_job(parent['template_id'], key, digest, parent['base_draft_version'],
        source_revision=parent['source_revision'], output_mode='structure_only',
        workbench_session_id=session_id, workbench_target_version=version)
    from .structure_repair_policy import next_attempt
    job.update(parent_job_id=parent['job_id'], parent_run_id=parent['hermes_run_id'], repair_attempt=next_attempt(parent),
        repair_original_structure=copy.deepcopy(original), repair_plan=plan, repair_protocol_version=2, max_calls=1, planned_calls=1,
        deadline_utc=deadline_for_calls(job['created_at'], 1), workbench_message_id='structure-repair:' + key)
    if parent.get('repair_attempt'):
        from .structure_repair_feedback import attach_previous_candidate
        attach_previous_candidate(job, original, completed_output, plan, bundle)
    return admit_repair(jobs, job, parent)
