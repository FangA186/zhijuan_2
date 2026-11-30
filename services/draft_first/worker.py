"""Execute draft generation and operations with bounded repair and no blind replay."""
import copy
from services.api.repositories import PostgresJobRepository
from .candidate_store import load_candidate, save_candidate
from .generation_policy import complete_generation, fallback_after_failed_patch, handle_validation_failure
from .repository import DraftRepository
from .runtime import DraftRuntime, next_request
from .repository_base import now
from . import material_readings
from .difficulty_plan import resolve_plan


def run_draft_job(job_id, *, repository=None, runtime=None):
    jobs = repository or PostgresJobRepository()
    drafts = DraftRepository(jobs)
    job = jobs.get_by_job_id(job_id)
    if not job or job['status'] != 'QUEUED':
        return
    job = jobs.replace({**job, 'status': 'RUNNING', 'started_at': job.get('started_at') or now()}, job['version'])
    agent = runtime or DraftRuntime()

    def update(**fields):
        nonlocal job
        latest = jobs.get_by_job_id(job_id)
        if not latest or latest.get('stop_requested') or latest.get('control_interrupt'):
            raise RuntimeError('初稿任务已中断')
        job = jobs.replace({**latest, **fields}, latest['version'])
        return job

    def cancelled():
        latest = jobs.get_by_job_id(job_id)
        return not latest or latest['status'] != 'RUNNING' or latest.get('stop_requested')

    try:
        while True:
            role, payload = _role_payload(job)
            request = next_request(job, role, payload)
            update(active_request=request, hermes_run_id=None,
                   attempts=[*job['attempts'], {'task_ref': request['task_ref'], 'role': role, 'status': 'DISPATCHING'}])

            def emit(event):
                if event.get('event') in {'hermes_run_admitted', 'run_admitted'}:
                    update(hermes_run_id=event.get('run_id') or event.get('session_id') or event.get('task_ref'))

            result = agent.run(job, None, None, emit, cancelled)
            run_fields = {
                'usage': {**job['usage'], request['task_ref']: dict(result.usage)},
                'candidate': None,
                'attempts': [*job['attempts'][:-1], {**job['attempts'][-1], 'status': result.status,
                                                    'error_code': result.error_code,
                                                    'run_id': job.get('hermes_run_id')}],
            }
            if result.payload is not None and not (job['job_kind'] == 'draft_generation' and job.get('pending_node_patch')):
                run_fields['candidate_ref'] = save_candidate(job, copy.deepcopy(result.payload))
            update(**run_fields)
            patching = job['job_kind'] == 'draft_generation' and bool(job.get('pending_node_patch'))
            if result.status != 'SUCCEEDED' and patching and not (cancelled() or str(result.error_code).startswith('HERMES_OUTPUT_INVALID')):
                fallback_after_failed_patch(drafts, job, f'节点补丁未完成({result.status})', update, _finish)
                return
            if result.status in {'UNKNOWN', 'TIMED_OUT'}:
                _finish(drafts, job, 'RECONCILING', 'AI结果尚待核对，保留原运行，不自动重发')
                return
            if result.status == 'BUDGET_EXCEEDED':
                _finish(drafts, job, 'PAUSED', '预算不足，请调整后再继续')
                return
            if cancelled():
                _finish(drafts, job, 'CANCELLED', '任务已取消，结果未应用')
                return
            if result.status != 'SUCCEEDED' and not str(result.error_code).startswith('HERMES_OUTPUT_INVALID'):
                from services.agent_runtime.failure_messages import failure_message
                message = failure_message(result.error_code, 'AI处理未完成，已保留上一可用版本')
                if role == material_readings.ROLE:
                    origin = material_readings.next_page(job)['pdf_origin']
                    message = f'{origin["filename"]} 第 {origin["page"]} 页读图失败。{message}'
                _finish(drafts, job, 'FAILED', message)
                return
            if role == material_readings.ROLE:
                try:
                    readings = material_readings.accept_reading(job, material_readings.next_page(job), result.payload)
                except ValueError as exc:
                    _finish(drafts, job, 'PAUSED', str(exc))
                    return
                update(material_readings=readings)
                continue
            try:
                checked = _checked_payload(job, result.payload)
                if job['job_kind'] == 'draft_generation':
                    complete_generation(drafts, job, checked, update)
                elif job['job_kind'] == 'draft_review':
                    drafts.complete_review(job, checked)
                else:
                    drafts.complete_operation(job, checked)
                return
            except (ValueError, KeyError, TypeError) as exc:
                if handle_validation_failure(drafts, job, role, result.payload, exc, update, _finish):
                    return
    except Exception:
        latest = jobs.get_by_job_id(job_id)
        if latest and latest.get('control_interrupt'):
            return
        if latest and latest['status'] == 'RUNNING':
            job = jobs.replace({**latest, 'status': 'RECONCILING',
                                'error': '执行中断，需核对原运行；不会重新调用'}, latest['version'])
            _finish(drafts, job, 'RECONCILING', '执行中断，需核对原运行；不会重新调用')


def _role_payload(job):
    repairing = bool(job.get('validation_error'))
    if job['job_kind'] == 'draft_generation':
        if job.get('pending_node_patch'):
            return 'paper_editor', copy.deepcopy(job['pending_node_patch']['payload'])
        frozen = job['input']
        page = material_readings.next_page(job)
        if page:
            return material_readings.ROLE, material_readings.reading_request(job, page)
        readings = [source for row in frozen.get('vision', []) if 'pdf_origin' in row
                    for source in job['material_readings'][row['asset_id']]]
        # Answer-card/delivery choices affect layout and downloads only; the author
        # always receives the same academic request for every delivery mode.
        author_spec = {key: value for key, value in frozen['spec'].items() if key != 'paper_delivery'}
        payload = {'phase': 'draft_first_content', 'spec': author_spec,
                   'sources': [*frozen['sources'], *readings],
                   'catalogue': list(frozen['catalogue'].values()), 'reference_structure': frozen['structure'],
                   'reading_volumes': frozen.get('reading_volumes') or []}
        from .layout_only_input import layout_only_author_payload
        payload = layout_only_author_payload(payload)
        plan = resolve_plan(job)
        if plan:
            payload['difficulty_plan'] = plan
        role = 'draft_author'
    elif job['job_kind'] == 'draft_review':
        payload = {'phase': 'review', **job['input'],
                   'allowed_review_node_ids': [n['node_id'] for n in job['input']['document']['nodes']]}
        role = 'paper_reviewer'
    else:
        data = job['input']
        intent = data['request']['intent']
        role = 'scoring_planner' if intent == 'SCORING' else 'paper_editor'
        payload = {'phase': intent.lower(), **data}
        if intent == 'SCORING':
            payload['allowed_score_owners'] = [{k: n.get(k) for k in ('node_id', 'kind', 'number_label')}
                                               for n in data['document']['nodes']]
            payload['owner_id_rule'] = '评分owner仅使用allowed_score_owners中的node_id，禁止使用教材目录ID、source_refs或原卷题号。'
    if repairing:
        payload = {**payload, 'previous_candidate': load_candidate(job),
                   'validation_issues': [job['validation_error']]}
    return role, payload


def _checked_payload(job, payload):
    if not isinstance(payload, dict):
        raise ValueError('AI未返回有效初稿对象')
    if job['job_kind'] == 'draft_generation':
        if job.get('pending_node_patch'):
            from .node_patch import apply_node_patch
            return apply_node_patch(job, load_candidate(job), job['pending_node_patch'], payload)
        from .generation_validation import check_generation
        return check_generation(job, payload)
    if job['job_kind'] == 'draft_review':
        ids = {n['node_id'] for n in job['input']['document']['nodes']}
        if payload.get('status') not in {'PASS', 'FAIL', 'REVIEW'} or not isinstance(payload.get('issues'), list):
            raise ValueError('质量检查结果无效')
        if any(not set(issue.get('node_ids', [])) <= ids for issue in payload['issues']):
            raise ValueError('质量检查node_ids只能引用当前document节点；允许ID：' + ','.join(sorted(ids)))
        return payload
    intent = job['input']['request']['intent']
    if intent == 'ASK':
        ids = {n['node_id'] for n in job['input']['document']['nodes']}
        ids.update(source['id'] for source in job['input'].get('sources', []))
        if not isinstance(payload.get('answer'), str) or not set(payload.get('citations', [])) <= ids:
            raise ValueError('回答或引用节点无效')
        if payload.get('operations'):
            raise ValueError('提问不能包含写操作')
        return {'answer': payload['answer'], 'citations': payload.get('citations', [])}
    if intent == 'SCORING':
        from .scoring import apply_scoring_plan
        current = job['input'].get('scoring')
        return apply_scoring_plan(job['input']['document'], payload, current)
    from .document import apply_proposal
    proposal = {'intent': 'MODIFY',
                'base_content_revision': job['input']['request']['base_content_revision'],
                'target_node_ids': job['input']['request']['target_node_ids'],
                'operations': payload.get('operations'),
                'summary': payload.get('summary'),
                'questions': payload.get('questions', [])}
    outcome = apply_proposal(job['input']['document'], proposal)
    return {**proposal, 'diff': outcome['diff'], 'impact': outcome['impact']}


def _finish(drafts, job, status, error):
    if job['job_kind'] == 'draft_generation':
        drafts.finish_job(job, status, error)
    elif job['job_kind'] == 'draft_review':
        drafts.fail_review(job, status, error)
    else:
        drafts.fail_operation(job, status, error)
