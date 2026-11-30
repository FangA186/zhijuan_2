"""One bootstrap call, explicit GET-only reconciliation, and native-only adoption."""
from datetime import datetime, timezone
import re
from services.template_documents.jobs import ParseJobRepository
from .native_binding_jobs import check_native_binding, save_native_binding
from .plan_resume_guard import digest


def update(jobs, job_id, **changes):
    job = jobs.get(job_id)
    if not job:
        raise ValueError('绑定任务不存在')
    if job['status'] in {'COMPLETED', 'CANCELLED', 'FAILED'}:
        return job
    return jobs.replace({**job, **changes}, job['version'])


def fail(jobs, job_id, **changes):
    result = update(jobs, job_id, **changes)
    from .native_binding_jobs import sync_native_failure
    sync_native_failure(jobs.jobs, result)
    return result


def run_native_binding(job_id, *, repository=None, runtime=None, reconcile=False):
    jobs = ParseJobRepository(repository)
    job = jobs.get(job_id)
    if not job or not job.get('native_bootstrap'):
        return None
    expected = 'RECONCILING' if reconcile else 'QUEUED'
    if job['status'] != expected:
        return job
    if reconcile and not job.get('hermes_run_id'):
        return job  # No inferred absence and no automatic POST.
    if runtime is None:
        from .native_binding_runtime import NativeBindingRuntime
        runtime = NativeBindingRuntime()
    agent = runtime
    invoked = False
    if not reconcile:
        try:
            from .native_binding_deadline import execution_window
            window = execution_window(job)
            job = jobs.replace({**job, 'status': 'RUNNING', 'stage': 'preprocessing',
                **window}, job['version'])
        except RuntimeError:
            return jobs.get(job_id)  # Another delivery already owns this version.
        except (ValueError, KeyError, TypeError):
            return fail(jobs, job_id, status='FAILED', stage='failed',
                error_code='HERMES_NATIVE_BINDING_PREPARE_FAILED', native_local_diagnostic='LocalAdmissionExpired')
    if job.get('native_local_revalidation') and not reconcile:
        from .native_local_revalidation import run_local_revalidation
        return run_local_revalidation(jobs, job)
    try:
        if job.get('stop_requested'):
            return job
        bundle = check_native_binding(jobs.jobs, job)
        if not reconcile:
            patch = agent.prepare(job, bundle)
            if (not isinstance(patch, dict) or set(patch) != {'source_normalization'}
                    or not isinstance(patch['source_normalization'], dict) or not patch['source_normalization']):
                raise ValueError('初次绑定prepare只能返回受信source_normalization')
            job = update(jobs, job_id, **patch)
            bundle = check_native_binding(jobs.jobs, job)
        def emit(event):
            if event.get('task_ref') != 'workbench-structure-' + job_id:
                return
            if event.get('event') == 'hermes_run_completed':
                update(jobs, job_id, hermes_native_status=event.get('native_status'),
                       hermes_output_valid=event.get('output_valid') is True)
            if event.get('event') == 'hermes_run_admitted':
                rid = event.get('run_id')
                if not isinstance(rid, str) or not rid.startswith('run_'):
                    raise ValueError('原生运行ID不合法')
                current = jobs.get(job_id)
                if current.get('hermes_run_id') not in (None, rid):
                    raise ValueError('单call任务不能更换run')
                update(jobs, job_id, hermes_run_id=rid, run_ids=[rid])
            if event.get('event') == 'run_admitted' and event.get('engine') == 'deepseek_harness':
                rid = event.get('session_id') or event.get('task_ref')
                current = jobs.get(job_id)
                if current.get('hermes_run_id') not in (None, rid):
                    raise ValueError('单call任务不能更换run')
                update(jobs, job_id, hermes_run_id=rid, run_ids=[rid])
        if reconcile:
            result = agent.reconcile(job, bundle, job['hermes_run_id'])
        else:
            job = update(jobs, job_id, stage='parsing')
            invoked = True
            result = agent.parse(job, bundle, emit, lambda: bool(jobs.get(job_id).get('stop_requested')))
        job = jobs.get(job_id)
        if result.usage and result.usage.get('source') in {'budget_proxy', 'dsh_events'}:
            job = update(jobs, job_id, usage_runs=[dict(result.usage)], usage_status='reported')
        if result.status in {'UNKNOWN', 'TIMED_OUT'}:
            return update(jobs, job_id, status='RECONCILING', stage='reconciling',
                          error_code='HERMES_UPSTREAM_RESULT_UNKNOWN', reconcile_auto_poll=False)
        if result.status != 'SUCCEEDED' or not isinstance(result.payload, dict):
            return fail(jobs, job_id, status='FAILED', stage='failed',
                          error_code='HERMES_NATIVE_BINDING_FAILED', native_binding_terminal=result.status,
                          native_upstream_error_code=result.error_code)
        job = update(jobs, job_id, stage='validating', native_candidate=result.payload,
                     native_candidate_sha256=digest(result.payload), native_binding_terminal='SUCCEEDED')
        from .native_binding_compile import compile_initial_binding
        try:
            native = compile_initial_binding(bundle, job['native_frozen_structure'],
                result.payload, normalization=job['source_normalization'],
                **({'feedback': job['native_binding_feedback']} if job.get('native_binding_feedback') else {}))
        except Exception as exc:
            return fail(jobs, job_id, status='FAILED', stage='failed',
                error_code='HERMES_NATIVE_BINDING_REJECTED', native_rejection_diagnostic=str(exc)[:1000])
        job = jobs.get(job_id)
        return save_native_binding(jobs.jobs, job, native)
    except Exception as exc:
        current = jobs.get(job_id) or job
        uncertain = invoked or reconcile or bool(current.get('hermes_run_id'))
        finish = update if uncertain else fail
        return finish(jobs, job_id, status='RECONCILING' if uncertain else 'FAILED',
            stage='reconciling' if uncertain else 'failed', reconcile_auto_poll=False,
            error_code='HERMES_UPSTREAM_RESULT_UNKNOWN' if uncertain else 'HERMES_NATIVE_BINDING_PREPARE_FAILED',
            native_local_diagnostic=str(exc) if re.fullmatch(r'NATIVE_[A-Z0-9_]+', str(exc)) else type(exc).__name__)
