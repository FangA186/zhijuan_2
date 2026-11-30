"""One explicitly reviewed incident closeout; never a generic retry or admission rule."""
import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

JOB = 'd7135268-3287-4946-9d26-339aa4ba2b20'
SESSION = '0207c7ce-a39d-5ea2-ade7-1097ad8dd745'
TEMPLATE = '736867db-19ee-437a-8932-114a8a9057b8'
SOURCE_REVISION = 'd153cb48-7270-41ba-a456-efd66e44bcae'
SOURCE_SHA = '5d42ee367f4cf71816df6e4c9ec9adbd242f9f6b9216cc1a0de406dfe90e67de'
RUNNER_SHA = 'bcfa83f20d8e719988144a5a29e7dc17d2ceacd8731df96b14a87ce3a0f7e61a'
CODE = 'HERMES_LOCAL_PARSE_PHASE_EXPIRED'
MESSAGE = '本地解析阶段已过期；原任务保留，不自动重发。'
ROOT = Path(__file__).resolve().parents[2]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        separators=(',', ':')).encode()).hexdigest()


def closeout_snapshot(job, session, bundle, audit):
    """Pure validation. Audit is privileged local evidence, never client-supplied JSON."""
    bindings = {'job_id': JOB, 'job_kind': 'template_parse', 'template_id': TEMPLATE, 'workbench_session_id': SESSION,
                'source_revision': SOURCE_REVISION, 'planned_calls': 1, 'version': 7,
                'status': 'RECONCILING', 'error_code': 'HERMES_UPSTREAM_RESULT_UNKNOWN',
                'usage_status': 'unknown', 'output_mode': 'structure_only'}
    if any(job.get(k) != v for k, v in bindings.items()) or job.get('semantic_rebind') or job.get('repair_attempt'):
        raise ValueError('LOCAL_CLOSEOUT_JOB_CHANGED')
    if (session.get('session_id') != SESSION or session.get('version') != 2
            or (session.get('state', {}).get('task') or {}).get('id') != JOB):
        raise ValueError('LOCAL_CLOSEOUT_SESSION_CHANGED')
    originals = [a for a in bundle.get('assets', []) if a.get('role') == 'original']
    if len(originals) != 1 or originals[0].get('sha256') != SOURCE_SHA:
        raise ValueError('LOCAL_CLOSEOUT_SOURCE_CHANGED')
    positive = ('hermes_run_id', 'run_id', 'run_ids', 'provider_request_ids', 'usage', 'usage_runs',
        'output', 'output_structure', 'output_draft_version', 'partial', 'hermes_native_status',
        'hermes_output_valid', 'semantic_proposal', 'semantic_rejected_proposal', 'activity', 'run_refs', 'hermes_run_ids', 'provider_request_id', 'tokens_used', 'tokens_used_known')
    if (any(job.get(k) for k in positive) or (job.get('feedback') or {}).get('received_chars', 0)
            or any(job.get(k) is not None for k in ('hermes_native_status', 'hermes_output_valid'))):
        raise ValueError('LOCAL_CLOSEOUT_POSITIVE_OR_OUTPUT_EVIDENCE')
    started = datetime.fromisoformat(job['started_at'])
    deadline = datetime.fromisoformat(job['deadline_utc'])
    if (started.tzinfo is None or deadline.tzinfo is None or started <= deadline
            or job['started_at'] != '2026-10-21T09:51:51.210937+00:00'
            or job['deadline_utc'] != '2026-10-21T09:50:42.676156+00:00'):
        raise ValueError('LOCAL_CLOSEOUT_TIME_CHANGED')
    runner = ROOT / 'services/hermes_adapter/http_runner.py'
    if (hashlib.sha256(runner.read_bytes()).hexdigest() != RUNNER_SHA
            or runner.stat().st_mtime >= started.timestamp()):
        raise ValueError('LOCAL_CLOSEOUT_RUNNER_PROVENANCE_CHANGED')
    if (audit.get('classification') != 'inferred_from_trusted_control_flow'
            or audit.get('task_ref') != 'workbench-structure-' + JOB
            or audit.get('role') != 'template_structure_parser' or audit.get('model') != 'gpt-6.1-sol'
            or audit.get('job_snapshot_sha256') != digest(job)
            or audit.get('session_state_sha256') != digest(session['state'])
            or audit.get('source_bundle_sha256') != digest(bundle)
            or audit.get('runner_sha256') != RUNNER_SHA
            or audit.get('source_revision') != SOURCE_REVISION
            or audit.get('before_unique_queued_outbox') != 107
            or audit.get('before_worker_count') != 0
            or audit.get('control_flow_guard_verified') is not True):
        raise ValueError('LOCAL_CLOSEOUT_AUDIT_MISMATCH')
    updated = copy.deepcopy(job)
    updated.update(status='FAILED', stage='failed', error_code=CODE, version=job['version']+1,
                   updated_at=datetime.now(timezone.utc).isoformat())
    updated.setdefault('local_closeout_audits', []).append({**copy.deepcopy(audit),
        'prior_error_code': job['error_code'], 'prior_status': job['status'],
        'original_deadline_utc': job['deadline_utc'], 'cost_known': False,
        'original_code_recovered': False, 'message': MESSAGE})
    # Original error, usage, deadline, activity/history and run associations remain untouched.
    return updated
