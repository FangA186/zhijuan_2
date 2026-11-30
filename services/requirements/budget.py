"""Per-exam token reservations shared by understanding, planning, repair and authoring."""
import json
from services.api.repositories import PostgresJobRepository


class BudgetUnavailable(ValueError): pass


def reserve_state(state, ref, bound):
    if ref in state['calls']:
        raise BudgetUnavailable('调用已预留或结算，必须核对原运行，不能重复发送')
    used = sum(row.get('actual', row['reserved']) for row in state['calls'].values())
    if used + bound > state['limit_tokens']:
        raise BudgetUnavailable('本次出卷token额度不足，请补充额度后继续')
    state['calls'][ref] = {'reserved': bound, 'status': 'RESERVED'}
    return state


def settle_state(state, ref, usage, status):
    row = state['calls'][ref]
    total = usage.get('total_tokens')
    if type(total) is int and total >= 0:
        row.update(actual=total, status='SETTLED')
        if total > row['reserved']: state['blocked'] = True
    else:
        row['status'] = 'UNKNOWN'  # Never release a possibly billed reservation.
    row['result_status'] = status
    return state


class ExamTokenBudget:
    """Uses a separate existing job namespace; never overwritten by exam-store persistence."""
    def __init__(self, jobs=None): self.jobs = jobs or PostgresJobRepository()

    @staticmethod
    def configure(conn, exam_id, limit):
        if type(limit) is not int or not 1 <= limit <= 100000000:
            raise ValueError('请明确本次出卷的token总额度（1至100000000）')
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('budget:' + exam_id,))
        key = 'token-budget:' + exam_id
        row = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE', (key,)).fetchone()
        if row:
            state = row[0]
            if limit < state['limit_tokens']: raise ValueError('不能降低已设预算或重置已记账调用')
            state['limit_tokens'] = limit
            conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s', (json.dumps(state), key))
        else:
            state = {'job_kind': 'token_budget', 'status': 'COMPLETED', 'limit_tokens': limit, 'calls': {}}
            conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)', (key, json.dumps(state)))

    def mutate(self, exam_id, fn, *, required=True):
        with self.jobs.psycopg.connect(self.jobs.dsn) as conn, conn.transaction():
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('budget:' + exam_id,))
            key = 'token-budget:' + exam_id
            row = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE', (key,)).fetchone()
            if not row:
                if required: raise BudgetUnavailable('本次出卷尚未设置共享token预算')
                return False
            state = row[0]
            if state.get('blocked'): raise BudgetUnavailable('实际用量超过预留边界，需要人工核对预算')
            state = fn(state)
            conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s', (json.dumps(state), key))
            return True

    def reserve(self, request):
        # UTF-8 bytes bound input token count conservatively; include the Skill envelope.
        bound = len(json.dumps(dict(request.input_payload), ensure_ascii=False).encode()) + 131072
        return self.mutate(request.budget_group_id, lambda state: reserve_state(state, request.task_ref, bound),
                           required=request.budget_required)

    def settle(self, request, result):
        return self.mutate(request.budget_group_id,
                           lambda state: settle_state(state, request.task_ref, dict(result.usage), result.status))
