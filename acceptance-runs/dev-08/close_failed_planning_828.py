"""Close the independently verified failed business run; billing stays UNKNOWN."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from services.api import settings
from services.api.planning_repository import PlanningRepository
from psycopg.conninfo import conninfo_to_dict, make_conninfo

JOB_ID = '72281677-efec-49aa-8c41-74dec85705b0'
RUN_ID = 'run_807149b9f1bf475b86ca6f93805a6aa5'
EVIDENCE = 'acceptance-runs/dev-08/astra/planning-828-independent-decision.json'
decision = json.loads((ROOT / EVIDENCE).read_text())
assert decision['status'] == 'PASS'
assert decision['classification'] == 'BUSINESS_FAILED_CONTRACT_INVALID_BILLING_UNKNOWN'
assert decision['job']['job_id'] == JOB_ID and all(decision['checks'].values())
ledger = 'file:/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite?mode=ro'

def billing_snapshot():
    with sqlite3.connect(ledger, uri=True) as connection:
        row = connection.execute('SELECT status,http_status,provider_request_id,prompt_tokens,completion_tokens,reserved_cny FROM reservations WHERE id=828').fetchone()
        pending = connection.execute("SELECT id FROM reservations WHERE status IN ('UNKNOWN','RESERVED') ORDER BY id").fetchall()
        return {'reservation_828': row, 'unresolved_ids': [item[0] for item in pending]}

before = billing_snapshot()
assert before['reservation_828'] == ('UNKNOWN', None, None, None, None, 1)
assert before['unresolved_ids'] == [578, 581, 719, 828]
params = conninfo_to_dict(os.environ['DATABASE_URL'])
assert params['host'] in ('127.0.0.1', 'localhost') and params['dbname'] == 'zhijuan_local'
params['dbname'] = 'zhijuan_dev08_acceptance_20260930'
repo = PlanningRepository(make_conninfo(**params))
job = repo.get('planning:current')
assert job['job_id'] == JOB_ID and job['run_id'] == RUN_ID
assert job['status'] in ('RECONCILING', 'FAILED')
now = datetime.now(timezone.utc).isoformat()
if job['status'] == 'RECONCILING':
    job.setdefault('reconciliation_history', []).append({
        'at': now, 'from_status': 'RECONCILING', 'from_error': job.get('error'),
        'decision': decision['classification'], 'reservation_id': 828, 'run_id': RUN_ID,
        'billing_status': 'UNKNOWN', 'original_http_status': None, 'original_provider_request_id': None,
        'evidence_ref': EVIDENCE, 'root_cause_inference': 'Same invalid strict output contract; original HTTP code was not recorded',
    })
    job.update(status='FAILED', updated_at=now,
        error='PLANNER_CONTRACT_INVALID_BILLING_UNKNOWN: 原生运行已失败且无可用输出；严格输出合同已修正，原HTTP状态与费用仍未知并保留占额')
    repo.replace(job, job['version'])
else:
    assert any(item.get('reservation_id') == 828 for item in job.get('reconciliation_history', []))
after = billing_snapshot()
assert before == after
report = {'status': 'BUSINESS_FAILURE_CLOSED_BILLING_PRESERVED', 'job_id': JOB_ID,
    'job_status': repo.get('planning:current')['status'], 'billing_before': before, 'billing_after': after,
    'model_replays': 0, 'ledger_writes': 0, 'new_outbox_events': 0, 'evidence_ref': EVIDENCE, 'recorded_at': now}
(ROOT / 'acceptance-runs/dev-08/generation/planning-828-business-failure-closed.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
