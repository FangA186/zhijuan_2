"""Planner candidate repair with unchanged teacher constraints and durable attempt history."""
import copy
from datetime import datetime, timedelta, timezone
from reference_code.adapter_contract import RunRequest
from services.blueprint.planner import bind_design, planning_input
from .catalogue import digest


def check_coverage(skeleton, candidate):
    context = skeleton.get('requirements_context')
    if not context: return
    selection=context.get('curriculum_selection')
    if selection:
        used={key for row in candidate.get('slots',[]) for key in row.get('knowledge_ids',[])}
        for book in selection['textbooks']:
            allowed={key for key,node in selection['catalogue'].items() if node.get('material_id')==book['material_id'] and not node['children']}
            if not used.intersection(allowed): raise ValueError('规划遗漏已选教材：'+book['title'])
    slots = {row['slot_id']: row for row in skeleton['slots']}
    for row in candidate.get('slots', []):
        expected = {r['id'] for r in slots.get(row['slot_id'], {}).get('teacher_requirement_bindings', [])}
        if set(row.get('requirement_ids') or []) != expected:
            raise ValueError('规划未逐槽覆盖教师确认的要求')


def repair_plan(repo, job, candidate, adapter, cancelled):
    from services.api.settings import settings
    skeleton = job['skeleton']
    def save(**fields):
        nonlocal job
        latest = repo.get_by_job_id(job['job_id'])
        if latest.get('stop_requested') or latest.get('control_interrupt'): raise RuntimeError('规划已取消')
        job = repo.replace({**latest, **fields}, latest['version'])
    candidate = copy.deepcopy(candidate)
    failures, seen, stalls = [], set(), 0
    while True:
        if cancelled(): return job, None
        save(planning_candidate=candidate)
        try:
            plan = bind_design(skeleton, candidate, {'task_ref': job['job_id'] + ':planner',
                'run_id': job.get('run_id'), 'model_id': settings.deepseek_model_id, 'usage': job.get('usage', {})})
            check_coverage(skeleton, candidate)
            save(planning_repair={**job.get('planning_repair', {}), 'status': 'VALIDATED', 'issues': []})
            return job, plan
        except (ValueError, KeyError, TypeError) as exc:
            # Bounded final-output validation feedback only, never hidden reasoning.
            issue = str(exc)[:1200]
            fingerprint = digest(candidate)
            stalls = stalls + 1 if failures and issue == failures[-1] else 0
            if fingerprint in seen or stalls >= 2:
                save(status='PAUSED', planning_repair={'status': 'NO_PROGRESS', 'issues': [issue],
                    'rounds': len(job.get('repair_attempts', []))}, error='规划修复无进展，请补充要求后继续')
                return job, None
            seen.add(fingerprint); failures.append(issue)
        attempt = len(job.get('repair_attempts', [])) + 1
        request = RunRequest(task_ref=f"{job['job_id']}:planner-repair:{attempt}", provider='custom:totokens',
            model_id=settings.deepseek_model_id, role='planner_repair', schema_name='planner-repair-v1',
            input_payload={'phase': 'repair_blueprint', 'confirmed_input': planning_input(job['spec_snapshot'], skeleton),
                           'previous_candidate': candidate, 'validation_issues': [issue]},
            skill_bundle_hash='', policy_hash='', max_iterations=1,
            deadline_utc=(datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(),
            capability_grant_ref='isolated-planner-repair-no-tools', budget_group_id=job.get('target_exam_id') if (skeleton.get('requirements_context') or {}).get('budget_enabled') else None)
        record = {'task_ref': request.task_ref, 'status': 'DISPATCHING'}
        save(repair_attempts=[*job.get('repair_attempts', []), record],
             planning_repair={'status': 'REPAIRING', 'issues': [issue], 'rounds': attempt})
        def emit(event):
            if event.get('event') == 'hermes_run_admitted':
                save(repair_attempts=[*job['repair_attempts'][:-1], {**job['repair_attempts'][-1], 'run_id': event.get('run_id')}])
        result = adapter.run_stage(request, emit, cancelled)
        save(repair_attempts=[*job['repair_attempts'][:-1], {**job['repair_attempts'][-1], 'status': result.status, 'usage': dict(result.usage)}],
             repair_candidate=copy.deepcopy(result.payload))
        if result.status in {'UNKNOWN', 'TIMED_OUT'}:
            save(status='RECONCILING', error='规划修复结果待核对，不重发原运行'); return job, None
        if result.status == 'BUDGET_EXCEEDED':
            save(status='PAUSED', planning_repair={'status': 'BUDGET', 'issues': ['本次出卷预算不足'], 'rounds': attempt}); return job, None
        if cancelled(): return job, None
        proposal = result.payload or {}
        if result.status != 'SUCCEEDED':
            save(status='FAILED', error='规划修复调用未完成，保留已记录候选'); return job, None
        if proposal.get('business_changes') or proposal.get('questions'):
            save(status='PAUSED', planning_repair={'status': 'NEEDS_CONFIRMATION', 'issues': proposal.get('questions') or ['修复需要调整业务要求'],
                'rounds': attempt, 'proposal': proposal.get('requirements_proposal')})
            return job, None
        candidate = proposal.get('blueprint')
        if not isinstance(candidate, dict): candidate = {}
