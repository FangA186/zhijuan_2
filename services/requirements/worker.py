"""Persist every candidate before checking; failures never imply free/retryable calls."""
import copy
from services.api.repositories import PostgresJobRepository
from .catalogue import digest
from .repository import RequirementsRepository
from .runtime import RequirementsRuntime, next_request
from .validation import validate_proposal, SourceStructureReview
from reference_code.adapter_contract import RunResult


def run_interpretation(job_id, *, repository=None, runtime=None):
    jobs = repository or PostgresJobRepository()
    sessions = RequirementsRepository(jobs)
    job = jobs.get_by_job_id(job_id)
    if not job or job['status'] != 'QUEUED': return
    agent = runtime or RequirementsRuntime()
    job = jobs.replace({**job, 'status': 'RUNNING'}, job['version'])
    frozen = job['input']
    sources = frozen['sources']
    chunks = sources if len(sources) > 1 else []
    def update(**fields):
        nonlocal job
        latest = jobs.get_by_job_id(job_id)
        if not latest or latest.get('stop_requested') or latest.get('control_interrupt'):
            raise RuntimeError('需求理解已中断')
        job = jobs.replace({**latest, **fields}, latest['version'])
    def cancelled():
        latest = jobs.get_by_job_id(job_id)
        return (not latest or latest['status'] != 'RUNNING' or latest.get('stop_requested')
                or not sessions.current(job))
    try:
        while True:
            if cancelled():
                update(status='CANCELLED', error='要求、教材或材料已变化，未应用旧结果'); break
            index = len(job['chunks'])
            partial = index < len(chunks)
            current_sources = [chunks[index]] if partial else sources
            payload = {'phase': 'extract_requirement_chunk' if partial else 'interpret_requirements',
                       'sources': current_sources, 'catalogue': list(frozen['catalogue'].values()),
                       'structure': frozen['structure'], 'teacher_form': frozen['values'],
                       'prior_extractions': [] if partial else job['chunks']}
            repairing = bool(job.get('validation_error'))
            if repairing:
                payload = {**payload, 'previous_candidate': job.get('candidate'),
                           'validation_issues': [job['validation_error']], 'confirmed_requirements': None}
            role = 'planner_repair' if repairing else 'requirements_interpreter'
            reviewing = job.get('review_pending')
            if reviewing:
                role = 'requirements_reviewer'
                current_sources = sources
                payload = {'phase': 'review_requirements', 'sources': current_sources,
                           'candidate': reviewing, 'catalogue': list(frozen['catalogue'].values()),
                           'teacher_form': frozen['values'], 'structure': frozen['structure']}
            if frozen.get('curriculum_selection'):
                payload['curriculum_selection'] = copy.deepcopy(frozen['curriculum_selection'])
            recovered = job.get('recovered_result')
            if recovered:
                request = job['active_request']
                result = RunResult(recovered['status'], recovered.get('payload'), (), recovered.get('usage') or {}, recovered.get('error_code'))
                update(recovered_result=None)
            else:
                request = next_request(job, role, payload)
                update(active_request=request, hermes_run_id=None,
                       attempts=[*job['attempts'], {'task_ref': request['task_ref'], 'role': role, 'status': 'DISPATCHING'}])
                def emit(event):
                    if event.get('event') == 'hermes_run_admitted': update(hermes_run_id=event.get('run_id'))
                result = agent.run(job, None, None, emit, cancelled)
            from services.workbench.control_fence import settle_interruption
            if settle_interruption(jobs, job, result):
                sessions.publish(jobs.get_by_job_id(job_id)); return
            update(usage={**job['usage'], request['task_ref']: dict(result.usage)},
                   candidate=copy.deepcopy(result.payload),
                   attempts=[*job['attempts'][:-1], {**job['attempts'][-1], 'status': result.status, 'run_id': job.get('hermes_run_id')}])
            if result.status in {'UNKNOWN', 'TIMED_OUT'}:
                update(status='RECONCILING', error='本次AI结果尚待核对，保留原运行，不自动重发'); break
            if result.status == 'BUDGET_EXCEEDED':
                update(status='PAUSED', paused_reason='BUDGET', error='预算不足，请补充预算后继续'); break
            if cancelled():
                update(status='CANCELLED', error='要求已变化或已取消，结果未应用'); break
            if result.status != 'SUCCEEDED' and not str(result.error_code).startswith('HERMES_OUTPUT_INVALID'):
                from services.agent_runtime.failure_messages import failure_message
                update(status='FAILED', error=failure_message(result.error_code, 'AI理解服务未完成，原要求保留')); break
            try:
                if reviewing:
                    from .semantic_review import validate_review
                    verdict = validate_review(result.payload, current_sources)
                    record = {'candidate_hash': digest(reviewing), 'input_hash': frozen['input_hash'],
                              'task_ref': request['task_ref'], 'verdict': verdict}
                    reviews = [*job.get('semantic_reviews', []), record]
                    if verdict['status'] == 'FAIL':
                        update(candidate=reviewing, review_pending=None, semantic_reviews=[],
                               review_history=[*job.get('review_history', []), *reviews])
                        raise ValueError('AI语义复核发现：' + '; '.join(i['message'] for i in verdict['issues']))
                    if verdict['status'] == 'REVIEW':
                        update(status='COMPLETED', review_pending=None, semantic_reviews=reviews,
                               result={**job['review_checked'], 'proposal': reviewing,
                                       'questions': list(dict.fromkeys([*job['review_checked']['questions'], *[i['message'] for i in verdict['issues']]]))})
                        break
                    update(semantic_reviews=reviews)
                    covered = {sid for row in reviews for sid in row['verdict']['source_ids']}
                    if not covered.issuperset({s['id'] for s in sources}): continue
                    update(status='COMPLETED', review_pending=None,
                           result={'proposal': reviewing, **job['review_checked']}, validation_error=None)
                    break
                proposal = result.payload
                if repairing and isinstance(proposal, dict):
                    if proposal.get('business_changes'):
                        update(status='COMPLETED', result={'proposal': proposal.get('requirements_proposal'),
                            'questions': proposal.get('questions') or ['修复建议需要教师补充确认，请修改要求后重新理解。']}); break
                    proposal = proposal.get('requirements_proposal')
                if not isinstance(proposal, dict): raise ValueError('AI未返回需求候选')
                checked = validate_proposal(proposal, current_sources, frozen['catalogue'], frozen['structure'],
                                            frozen['values']['total_score_x100'], partial=partial)
                if partial:
                    update(chunks=[*job['chunks'], proposal], validation_error=None, repair_stalls=0)
                    continue
                update(review_pending=proposal, review_checked=checked, semantic_reviews=[], validation_error=None)
                continue
            except SourceStructureReview as exc:
                update(status='PAUSED', error=str(exc), validation_error=str(exc)); break
            except ValueError as exc:
                if reviewing and job.get('review_pending'):
                    update(status='PAUSED', error='AI语义复核结果不完整或引用无效，未允许确认'); break
                issue = str(exc)
                fingerprint = digest(job.get('candidate'))
                stalls = job.get('repair_stalls', 0) + 1 if issue == job.get('validation_error') else 0
                repeated = fingerprint in job.get('seen_candidates', [])
                update(validation_error=issue, repair_stalls=stalls,
                       seen_candidates=[*job.get('seen_candidates', []), fingerprint])
                repairs = sum(attempt['role'] == 'planner_repair' for attempt in job['attempts'])
                if stalls >= 2 or repeated or repairs >= 3:
                    update(status='PAUSED', error='自动修正已停止，已有要求保留。待处理：' + issue); break
    except Exception:
        latest = jobs.get_by_job_id(job_id)
        if latest and latest.get('control_interrupt'): return
        if latest and latest['status'] == 'RUNNING':
            job = jobs.replace({**latest, 'status': 'RECONCILING', 'error': '执行中断，需核对原运行；不会重新调用'}, latest['version'])
    sessions.publish(job)
