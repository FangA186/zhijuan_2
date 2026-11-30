"""Cancellation and per-item retry operations for phase-2 exam batch runs."""
from services.workbench.repository import WorkbenchConflict
from .auth import assert_owner
from .run_projection import project_batch_run


def cancel_run_remaining(repo, run_id: str, owner_id: str, key: str) -> dict:
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        run_row, items = repo._load_run(conn, run_id, lock=True)
        assert_owner(run_row[3], owner_id)
        sid = run_row[2]
        command = f'batch-run-cancel:{run_id}:{key}'
        fingerprint = repo.hash([run_id, owner_id, 'cancel'])
        if repo._prior(conn, sid, command, fingerprint):
            return project_batch_run(conn, run_row, items)
        conn.execute('UPDATE exam_batch_runs SET cancel_requested=true, updated_at=now() WHERE run_id=%s', (run_id,))
        conn.execute(
            "UPDATE exam_batch_outbox SET status='CANCELLED', updated_at=now() WHERE run_id=%s AND status='PENDING'",
            (run_id,),
        )
        conn.execute(
            "UPDATE exam_batch_run_items SET status='CANCELLED', updated_at=now() "
            "WHERE run_id=%s AND status IN ('PENDING','PAUSED_BUDGET')",
            (run_id,),
        )
        in_flight = conn.execute(
            "SELECT 1 FROM exam_batch_run_items WHERE run_id=%s AND status IN ('QUEUED','RUNNING','RECONCILING')",
            (run_id,),
        ).fetchone()
        if not in_flight:
            conn.execute("UPDATE exam_batch_runs SET status='CANCELLED', updated_at=now() WHERE run_id=%s", (run_id,))
        repo._command(conn, command, sid, 1, fingerprint, {'cancelled': True})
        run_row, items = repo._load_run(conn, run_id)
        return project_batch_run(conn, run_row, items)


def retry_run_item(
    repo, run_id: str, item_id: str, owner_id: str, key: str,
    authorize_model: bool, *, extra_budget_tokens: int = 0,
) -> dict:
    if authorize_model is not True:
        raise ValueError('重试单卷需要明确允许 AI 调用')
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        run_row, _ = repo._load_run(conn, run_id, lock=True)
        assert_owner(run_row[3], owner_id)
        sid = run_row[2]
        command = f'batch-item-retry:{run_id}:{item_id}:{key}'
        fingerprint = repo.hash([run_id, item_id, owner_id, extra_budget_tokens])
        if repo._prior(conn, sid, command, fingerprint):
            run_row, items = repo._load_run(conn, run_id)
            return project_batch_run(conn, run_row, items)
        if run_row[4] == 'parallel_ab' and run_row[12] != 'READY':
            raise WorkbenchConflict('A/B 共享蓝图尚未冻结，无法单独重试子卷')
        item = conn.execute(
            'SELECT status, attempt_count FROM exam_batch_run_items WHERE run_id=%s AND item_id=%s FOR UPDATE',
            (run_id, item_id),
        ).fetchone()
        if not item:
            raise ValueError('批次明细项不存在')
        if item[0] == 'RECONCILING':
            raise WorkbenchConflict('该卷费用回执核对中，禁止重复发起付费重试')
        if item[0] not in {'FAILED', 'CANCELLED', 'PAUSED_BUDGET'}:
            raise WorkbenchConflict('仅失败、已取消或预算暂停的子卷可重试')
        next_attempt = item[1] + 1
        if extra_budget_tokens > 0:
            conn.execute(
                'UPDATE exam_batch_runs SET budget_tokens_limit=budget_tokens_limit+%s, updated_at=now() WHERE run_id=%s',
                (extra_budget_tokens, run_id),
            )
        conn.execute(
            "UPDATE exam_batch_runs SET status='RUNNING', cancel_requested=false, updated_at=now() WHERE run_id=%s",
            (run_id,),
        )
        conn.execute(
            "UPDATE exam_batch_run_items SET status='PENDING', last_error=NULL, updated_at=now() WHERE item_id=%s",
            (item_id,),
        )
        conn.execute(
            "INSERT INTO exam_batch_outbox(dispatch_key,run_id,item_id,stage,status,attempt) "
            "VALUES (%s,%s,%s,'item_generation','PENDING',%s) ON CONFLICT DO NOTHING",
            (f'{run_id}:item:{item_id}:attempt:{next_attempt}', run_id, item_id, next_attempt),
        )
        repo._enqueue_dispatch_job(conn, run_id, sid)
        repo._command(conn, command, sid, 1, fingerprint, {'retried': True, 'attempt': next_attempt})
        run_row, items = repo._load_run(conn, run_id)
        return project_batch_run(conn, run_row, items)
