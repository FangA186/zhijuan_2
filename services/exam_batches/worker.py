"""Durable sequential batch dispatcher with restart recovery, blueprint gating and budget bounds."""
from copy import deepcopy
import json
from services.draft_first.repository import DraftRepository
from .blueprint import validate_shared_blueprint
from .budget import BudgetExceededError, BudgetUnboundedError, mark_call_reconciling, reserve_call_tokens, settle_call_tokens
from .dedup_summary import build_prior_public_avoidance
from .run_repository import BatchRunRepository
from .worker_state import enqueue_next_pending_item, recompute_run_status

_DEFAULT_BP_RESERVE = 12_000
_DEFAULT_ITEM_RESERVE = 25_000


def _run_blueprint_stage(conn, run_id: str, dispatch_key: str, blueprint_runner) -> bool:
    run = conn.execute(
        'SELECT frozen_manifest, blueprint_status, shared_blueprint FROM exam_batch_runs WHERE run_id=%s FOR UPDATE',
        (run_id,),
    ).fetchone()
    if not run or run[1] == 'READY':
        conn.execute("UPDATE exam_batch_outbox SET status='DONE', updated_at=now() WHERE dispatch_key=%s", (dispatch_key,))
        return True
    res_id = f'res:{dispatch_key}'
    try:
        reserve_call_tokens(conn, run_id=run_id, item_id=None, reservation_id=res_id,
                            stage='blueprint', upper_bound=_DEFAULT_BP_RESERVE)
    except (BudgetExceededError, BudgetUnboundedError) as exc:
        conn.execute("UPDATE exam_batch_runs SET blueprint_error=%s, updated_at=now() WHERE run_id=%s", (str(exc), run_id))
        return False
    conn.execute("UPDATE exam_batch_runs SET blueprint_status='RUNNING', status='BLUEPRINTING', updated_at=now() WHERE run_id=%s", (run_id,))
    variants = [r[0] or f'V{i + 1}' for i, r in enumerate(conn.execute(
        'SELECT variant_label FROM exam_batch_run_items WHERE run_id=%s ORDER BY position', (run_id,),
    ).fetchall())]
    outcome = blueprint_runner(run_id, run[0], variants)
    status = outcome.get('status')
    if status == 'UNKNOWN':
        mark_call_reconciling(conn, reservation_id=res_id)
        conn.execute(
            "UPDATE exam_batch_runs SET blueprint_status='RECONCILING', blueprint_error=%s, updated_at=now() WHERE run_id=%s",
            (outcome.get('error') or '共享蓝图调用回执未知，核对中', run_id),
        )
        return False
    if outcome.get('usage_tokens') is not None:
        settle_call_tokens(conn, reservation_id=res_id, actual_tokens=int(outcome['usage_tokens']),
                           receipt_id=outcome.get('receipt_id'))
    if status != 'COMPLETED':
        conn.execute(
            "UPDATE exam_batch_runs SET blueprint_status='FAILED', blueprint_error=%s, status='FAILED', updated_at=now() WHERE run_id=%s",
            (outcome.get('error') or '共享蓝图生成失败', run_id),
        )
        conn.execute("UPDATE exam_batch_outbox SET status='DONE', updated_at=now() WHERE dispatch_key=%s", (dispatch_key,))
        return False
    frozen_bp = validate_shared_blueprint(outcome['blueprint'], variants)
    conn.execute(
        "UPDATE exam_batch_runs SET shared_blueprint=%s::jsonb, blueprint_status='READY', blueprint_error=NULL, status='RUNNING', updated_at=now() "
        'WHERE run_id=%s',
        (json.dumps(frozen_bp, ensure_ascii=False), run_id),
    )
    items = conn.execute('SELECT item_id, frozen_input FROM exam_batch_run_items WHERE run_id=%s', (run_id,)).fetchall()
    for item_id, finput in items:
        updated = {**deepcopy(finput or {}), 'shared_blueprint': frozen_bp}
        conn.execute('UPDATE exam_batch_run_items SET frozen_input=%s::jsonb WHERE item_id=%s',
                     (json.dumps(updated, ensure_ascii=False), item_id))
    conn.execute("UPDATE exam_batch_outbox SET status='DONE', updated_at=now() WHERE dispatch_key=%s", (dispatch_key,))
    enqueue_next_pending_item(conn, run_id)
    return True


def _run_item_stage(conn, run_id: str, item_id: str, dispatch_key: str, attempt: int, jobs, item_admitter) -> bool:
    item = conn.execute(
        'SELECT child_session_id, frozen_input, status, attempt_count, position, group_id FROM exam_batch_run_items WHERE item_id=%s FOR UPDATE',
        (item_id,),
    ).fetchone()
    if not item or item[2] in {'COMPLETED', 'CANCELLED', 'RECONCILING'}:
        conn.execute("UPDATE exam_batch_outbox SET status='DONE', updated_at=now() WHERE dispatch_key=%s", (dispatch_key,))
        return True
    res_id = f'res:{dispatch_key}'
    try:
        reserve_call_tokens(conn, run_id=run_id, item_id=item_id, reservation_id=res_id,
                            stage='draft_generation', upper_bound=_DEFAULT_ITEM_RESERVE)
    except (BudgetExceededError, BudgetUnboundedError):
        return False
    frozen_input = deepcopy(item[1] or {})
    run_meta = conn.execute('SELECT mode, shared_blueprint FROM exam_batch_runs WHERE run_id=%s', (run_id,)).fetchone()
    if run_meta and item[4] > 0 and (run_meta[0] == 'parallel_ab' or (run_meta[0] == 'mixed_groups' and item[5])):
        shared_mats = (run_meta[1] or {}).get('shared_materials') if isinstance(run_meta[1], dict) else None
        avoid = build_prior_public_avoidance(
            conn, run_id, item[4], shared_mats, group_id=item[5] if run_meta[0] == 'mixed_groups' else None,
        )
        if run_meta[0] == 'parallel_ab' or avoid['prior_stem_count'] > 0:
            frozen_input['prior_public_avoidance'] = avoid
            conn.execute('UPDATE exam_batch_run_items SET frozen_input=%s::jsonb WHERE item_id=%s',
                         (json.dumps(frozen_input, ensure_ascii=False), item_id))
    conn.execute(
        "UPDATE exam_batch_run_items SET status='RUNNING', attempt_count=%s, updated_at=now() WHERE item_id=%s",
        (max(item[3], attempt), item_id),
    )
    conn.execute("UPDATE exam_batch_runs SET status='RUNNING', updated_at=now() WHERE run_id=%s", (run_id,))
    outcome = item_admitter(conn, run_id, item_id, item[0], frozen_input, attempt, jobs)
    status = outcome.get('status')
    if status == 'UNKNOWN':
        mark_call_reconciling(conn, reservation_id=res_id)
        return False
    if outcome.get('usage_tokens') is not None:
        settle_call_tokens(conn, reservation_id=res_id, actual_tokens=int(outcome['usage_tokens']),
                           receipt_id=outcome.get('receipt_id'))
    job_id = outcome.get('job_id')
    if status == 'QUEUED':
        conn.execute("UPDATE exam_batch_run_items SET status='QUEUED', current_job_id=%s, updated_at=now() WHERE item_id=%s", (job_id, item_id))
        conn.execute("UPDATE exam_batch_outbox SET status='DISPATCHED', updated_at=now() WHERE dispatch_key=%s", (dispatch_key,))
        return False
    final_status = 'COMPLETED' if status == 'COMPLETED' else 'FAILED'
    conn.execute(
        'UPDATE exam_batch_run_items SET status=%s, current_job_id=%s, last_error=%s, updated_at=now() WHERE item_id=%s',
        (final_status, job_id, outcome.get('error'), item_id),
    )
    conn.execute("UPDATE exam_batch_outbox SET status='DONE', updated_at=now() WHERE dispatch_key=%s", (dispatch_key,))
    enqueue_next_pending_item(conn, run_id)
    return True


def _default_admitter(conn, run_id, item_id, child_sid, frozen_input, attempt, jobs):
    row = conn.execute('SELECT version FROM workbench_sessions WHERE session_id=%s', (child_sid,)).fetchone()
    if not row:
        return {'status': 'FAILED', 'error': '子会话不存在'}
    job_id = DraftRepository(jobs).admit_generation(child_sid, row[0], f'{run_id}:{item_id}:a{attempt}', frozen_input)
    return {'status': 'QUEUED', 'job_id': job_id}


def advance_batch_run(run_id: str, *, jobs=None, blueprint_runner=None, item_admitter=None) -> str:
    """Process pending outbox entries for run_id sequentially; safe across worker restarts."""
    repo = BatchRunRepository(jobs)
    admitter = item_admitter or _default_admitter
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        while True:
            entry = conn.execute(
                "SELECT dispatch_key, item_id, stage, attempt FROM exam_batch_outbox "
                "WHERE run_id=%s AND status='PENDING' ORDER BY created_at LIMIT 1 FOR UPDATE",
                (run_id,),
            ).fetchone()
            if not entry:
                break
            dkey, item_id, stage, attempt = entry
            if stage == 'blueprint':
                if blueprint_runner is None:
                    conn.execute(
                        "UPDATE exam_batch_runs SET blueprint_status='FAILED', blueprint_error='未配置蓝图执行器', status='FAILED' WHERE run_id=%s",
                        (run_id,),
                    )
                    conn.execute("UPDATE exam_batch_outbox SET status='DONE' WHERE dispatch_key=%s", (dkey,))
                    break
                if not _run_blueprint_stage(conn, run_id, dkey, blueprint_runner):
                    break
            else:
                if not _run_item_stage(conn, run_id, item_id, dkey, attempt, repo.jobs, admitter):
                    break
        return recompute_run_status(conn, run_id)


def run_batch_dispatch(job_id: str, *, repository=None, blueprint_runner=None, item_admitter=None):
    repo = BatchRunRepository(repository)
    with repo.psycopg.connect(repo.dsn) as conn:
        row = conn.execute("SELECT snapshot->>'run_id' FROM generation_jobs WHERE snapshot->>'job_id'=%s", (job_id,)).fetchone()
    if not row or not row[0]:
        return
    advance_batch_run(row[0], jobs=repo.jobs, blueprint_runner=blueprint_runner, item_admitter=item_admitter)
