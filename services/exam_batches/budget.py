"""Per-call atomic token budget reservation, idempotent settlement and reconciling lock."""
import json


class BudgetExceededError(RuntimeError):
    """Raised when settled + in-flight reserved + next call upper bound exceeds budget."""


class BudgetUnboundedError(RuntimeError):
    """Raised when call input/output token upper bound cannot be proven."""


def estimate_call_upper_bound(body_bytes: bytes, *, protocol: str = 'deepseek-official',
                              explicit_max_output: int | None = None) -> int:
    """Compute a provably conservative token upper bound for one upstream LLM HTTP request."""
    if not isinstance(body_bytes, (bytes, bytearray)) or not body_bytes:
        raise BudgetUnboundedError('请求体为空，无法计算 token 上界')
    try:
        payload = json.loads(body_bytes.decode('utf-8'))
    except (UnicodeDecodeError, ValueError) as exc:
        raise BudgetUnboundedError('请求体非有效 JSON，无法界定输出上限') from exc
    if not isinstance(payload, dict):
        raise BudgetUnboundedError('请求体格式无效')
    out_cap = explicit_max_output
    if out_cap is None:
        if protocol in {'deepseek-official', 'anthropic-messages'}:
            out_cap = payload.get('max_tokens')
        elif protocol == 'openai-responses':
            out_cap = payload.get('max_output_tokens')
        elif protocol == 'openai-completions':
            out_cap = payload.get('max_completion_tokens') or payload.get('max_tokens')
        elif protocol == 'google-generative-ai':
            out_cap = (payload.get('generationConfig') or {}).get('maxOutputTokens')
    if type(out_cap) is not int or out_cap <= 0:
        raise BudgetUnboundedError('上游请求未设置有效输出 token 上限，暂停调用以保硬封顶')
    image_count = body_bytes.count(b'"image_url"') + body_bytes.count(b'"base64"')
    # Conservative bound: <= 1 token per 2 UTF-8 bytes + fixed protocol/schema overhead + image tiles.
    input_upper = (len(body_bytes) + 1) // 2 + 512 + image_count * 2048
    return input_upper + out_cap


def reserve_call_tokens(
    conn,
    *,
    run_id: str,
    item_id: str | None,
    reservation_id: str,
    stage: str,
    upper_bound: int,
) -> dict:
    """Atomically reserve upper_bound tokens before dispatching one upstream paid call."""
    if type(upper_bound) is not int or upper_bound <= 0:
        raise BudgetUnboundedError('无效的 token 预留上界')
    run = conn.execute(
        'SELECT budget_tokens_limit, settled_tokens, reserved_tokens, status, cancel_requested '
        'FROM exam_batch_runs WHERE run_id=%s FOR UPDATE',
        (run_id,),
    ).fetchone()
    if not run:
        raise ValueError('批次不存在')
    limit, settled, reserved, run_status, cancel_req = run
    existing = conn.execute(
        'SELECT status, reserved_tokens, settled_tokens FROM exam_batch_budget_reservations '
        'WHERE reservation_id=%s FOR UPDATE',
        (reservation_id,),
    ).fetchone()
    if existing:
        return {'reservation_id': reservation_id, 'status': existing[0], 'reserved_tokens': existing[1]}
    if cancel_req or run_status in {'CANCELLED', 'RECONCILING'}:
        raise BudgetExceededError('批次已取消或处于对账中，停止新增付费调用')
    if settled + reserved + upper_bound > limit:
        conn.execute(
            "UPDATE exam_batch_runs SET status='PAUSED_BUDGET', updated_at=now() "
            "WHERE run_id=%s AND status NOT IN ('RECONCILING', 'CANCELLED')",
            (run_id,),
        )
        if item_id:
            conn.execute(
                "UPDATE exam_batch_run_items SET status='PAUSED_BUDGET', last_error=%s, updated_at=now() "
                "WHERE item_id=%s AND status IN ('PENDING', 'QUEUED', 'RUNNING')",
                ('批次预算不足，已暂停未派发调用', item_id),
            )
        raise BudgetExceededError(
            f'批次预算上限 {limit} token 不足（已结算 {settled}，在途预留 {reserved}，本次需预留 {upper_bound}）'
        )
    conn.execute(
        'INSERT INTO exam_batch_budget_reservations(reservation_id,run_id,item_id,stage,status,reserved_tokens) '
        "VALUES (%s,%s,%s,%s,'RESERVED',%s)",
        (reservation_id, run_id, item_id, stage, upper_bound),
    )
    conn.execute(
        'UPDATE exam_batch_runs SET reserved_tokens=reserved_tokens+%s, updated_at=now() WHERE run_id=%s',
        (upper_bound, run_id),
    )
    if item_id:
        conn.execute(
            'UPDATE exam_batch_run_items SET reserved_tokens=reserved_tokens+%s, updated_at=now() WHERE item_id=%s',
            (upper_bound, item_id),
        )
    return {'reservation_id': reservation_id, 'status': 'RESERVED', 'reserved_tokens': upper_bound}


def settle_call_tokens(
    conn,
    *,
    reservation_id: str,
    actual_tokens: int,
    receipt_id: str | None = None,
) -> dict:
    """Idempotently settle a reservation using provider usage receipt; lock on over-run."""
    if type(actual_tokens) is not int or actual_tokens < 0:
        raise ValueError('实耗 token 必须为非负整数')
    res = conn.execute(
        'SELECT run_id, item_id, status, reserved_tokens, settled_tokens '
        'FROM exam_batch_budget_reservations WHERE reservation_id=%s FOR UPDATE',
        (reservation_id,),
    ).fetchone()
    if not res:
        raise ValueError('预算预留记录不存在')
    run_id, item_id, status, reserved_amt, prev_settled = res
    if status == 'SETTLED':
        return {'reservation_id': reservation_id, 'status': 'SETTLED', 'settled_tokens': prev_settled, 'duplicate': True}
    if status == 'RELEASED':
        return {'reservation_id': reservation_id, 'status': 'RELEASED', 'settled_tokens': 0, 'duplicate': True}
    conn.execute('SELECT 1 FROM exam_batch_runs WHERE run_id=%s FOR UPDATE', (run_id,))
    conn.execute(
        "UPDATE exam_batch_budget_reservations SET status='SETTLED', settled_tokens=%s, receipt_id=%s, updated_at=now() "
        'WHERE reservation_id=%s',
        (actual_tokens, receipt_id, reservation_id),
    )
    overrun = actual_tokens > reserved_amt
    conn.execute(
        'UPDATE exam_batch_runs SET reserved_tokens=GREATEST(0, reserved_tokens-%s), '
        'settled_tokens=settled_tokens+%s, '
        "status=CASE WHEN %s THEN 'RECONCILING' ELSE status END, updated_at=now() WHERE run_id=%s",
        (reserved_amt, actual_tokens, overrun, run_id),
    )
    if item_id:
        conn.execute(
            'UPDATE exam_batch_run_items SET reserved_tokens=GREATEST(0, reserved_tokens-%s), '
            'settled_tokens=settled_tokens+%s, updated_at=now() WHERE item_id=%s',
            (reserved_amt, actual_tokens, item_id),
        )
    return {
        'reservation_id': reservation_id,
        'status': 'SETTLED',
        'settled_tokens': actual_tokens,
        'released_delta': max(0, reserved_amt - actual_tokens),
        'overrun': overrun,
        'duplicate': False,
    }


def mark_call_reconciling(conn, *, reservation_id: str) -> dict:
    """When receipt is missing/unknown, keep reserved_tokens locked until reconciled."""
    res = conn.execute(
        'SELECT run_id, item_id, status, reserved_tokens FROM exam_batch_budget_reservations '
        'WHERE reservation_id=%s FOR UPDATE',
        (reservation_id,),
    ).fetchone()
    if not res:
        raise ValueError('预算预留记录不存在')
    run_id, item_id, status, reserved_amt = res
    if status in {'SETTLED', 'RELEASED'}:
        return {'reservation_id': reservation_id, 'status': status, 'reserved_tokens': 0}
    conn.execute(
        "UPDATE exam_batch_budget_reservations SET status='RECONCILING', updated_at=now() WHERE reservation_id=%s",
        (reservation_id,),
    )
    conn.execute("UPDATE exam_batch_runs SET status='RECONCILING', updated_at=now() WHERE run_id=%s", (run_id,))
    if item_id:
        conn.execute(
            "UPDATE exam_batch_run_items SET status='RECONCILING', last_error=%s, updated_at=now() WHERE item_id=%s",
            ('请求已发出但费用回执未知，核对中，不自动重发', item_id),
        )
    return {'reservation_id': reservation_id, 'status': 'RECONCILING', 'reserved_tokens': reserved_amt}
