"""State recomputation and sequential outbox progression for batch runs."""


def recompute_run_status(conn, run_id: str) -> str:
    run = conn.execute(
        'SELECT status, blueprint_status, cancel_requested FROM exam_batch_runs WHERE run_id=%s FOR UPDATE',
        (run_id,),
    ).fetchone()
    if not run:
        return 'FAILED'
    cur_status, bp_status, cancel_req = run
    if bp_status == 'RECONCILING':
        nxt = 'RECONCILING'
    elif bp_status == 'FAILED':
        nxt = 'FAILED'
    else:
        statuses = [r[0] for r in conn.execute(
            'SELECT status FROM exam_batch_run_items WHERE run_id=%s ORDER BY position', (run_id,),
        ).fetchall()]
        if any(s == 'RECONCILING' for s in statuses):
            nxt = 'RECONCILING'
        elif any(s in {'QUEUED', 'RUNNING'} for s in statuses):
            nxt = 'RUNNING'
        elif any(s == 'PAUSED_BUDGET' for s in statuses) or cur_status == 'PAUSED_BUDGET':
            nxt = 'PAUSED_BUDGET'
        elif any(s == 'PENDING' for s in statuses):
            nxt = 'RUNNING'
        elif all(s == 'COMPLETED' for s in statuses):
            nxt = 'COMPLETED'
        elif all(s == 'CANCELLED' for s in statuses) or (cancel_req and not any(s == 'COMPLETED' for s in statuses)):
            nxt = 'CANCELLED'
        elif any(s == 'COMPLETED' for s in statuses):
            nxt = 'PARTIAL_FAILED'
        else:
            nxt = 'FAILED'
    conn.execute('UPDATE exam_batch_runs SET status=%s, updated_at=now() WHERE run_id=%s', (nxt, run_id))
    return nxt


def enqueue_next_pending_item(conn, run_id: str) -> bool:
    cancel = conn.execute('SELECT cancel_requested, status FROM exam_batch_runs WHERE run_id=%s', (run_id,)).fetchone()
    if not cancel or cancel[0] or cancel[1] in {'PAUSED_BUDGET', 'RECONCILING', 'CANCELLED'}:
        return False
    nxt = conn.execute(
        "SELECT item_id, attempt_count FROM exam_batch_run_items WHERE run_id=%s AND status='PENDING' ORDER BY position LIMIT 1",
        (run_id,),
    ).fetchone()
    if not nxt:
        return False
    attempt = nxt[1] + 1
    conn.execute(
        "INSERT INTO exam_batch_outbox(dispatch_key,run_id,item_id,stage,status,attempt) "
        "VALUES (%s,%s,%s,'item_generation','PENDING',%s) ON CONFLICT DO NOTHING",
        (f'{run_id}:item:{nxt[0]}:attempt:{attempt}', run_id, nxt[0], attempt),
    )
    return True
