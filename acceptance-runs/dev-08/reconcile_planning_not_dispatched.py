"""One explicitly evidenced local pre-dispatch failure. Never replays a model request."""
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

JOB_ID = 'bb0674c1-099a-4db3-bdab-229db46a251c'
RUN_ID = 'run_f0bf3cb748c044b89f04e177c3b13b0b'
RESERVATION = 827
OUT = ROOT / 'acceptance-runs/dev-08/generation'
EVIDENCE = ROOT / 'acceptance-runs/dev-08/astra/planning-pre-dispatch-independent-r2.json'
review = json.loads(EVIDENCE.read_text())
assert review['classification'] == 'NOT_DISPATCHED'
assert review['reservation_id'] == RESERVATION and review['planning_job_id'] == JOB_ID
params = conninfo_to_dict(os.environ['DATABASE_URL'])
assert params['host'] in ('localhost', '127.0.0.1') and params['dbname'] == 'zhijuan_local'
params['dbname'] = 'zhijuan_dev08_acceptance_20260930'
repo = PlanningRepository(make_conninfo(**params))
job = repo.get('planning:current')
assert job['job_id'] == JOB_ID and job['run_id'] == RUN_ID
assert job['status'] in ('RECONCILING', 'FAILED')
ledger = '/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite'
now = datetime.now(timezone.utc).isoformat()
with sqlite3.connect(f'file:{ledger}?mode=rw', uri=True) as conn:
    conn.execute('BEGIN IMMEDIATE')
    row = conn.execute('SELECT status,created_at,updated_at,http_status FROM reservations WHERE id=?', (RESERVATION,)).fetchone()
    assert row and row[0] in ('UNKNOWN', 'NOT_DISPATCHED')
    others = conn.execute("SELECT id,status FROM reservations WHERE id<>? AND status IN ('UNKNOWN','RESERVED') ORDER BY id", (RESERVATION,)).fetchall()
    assert others == [(578, 'UNKNOWN'), (581, 'UNKNOWN'), (719, 'UNKNOWN')]
    before = OUT / 'planning-not-dispatched-reconciliation.before.json'
    if not before.exists():
        with before.open('x') as stream:
            json.dump({'reservation_id': RESERVATION, 'original_row': row,
                'job_id': JOB_ID, 'original_job_status': job['status'], 'original_job_error': job.get('error'),
                'other_unresolved': others, 'evidence_ref': str(EVIDENCE.relative_to(ROOT)),
                'recorded_at': now}, stream, ensure_ascii=False, indent=2)
    conn.execute("UPDATE reservations SET status='NOT_DISPATCHED',updated_at=? WHERE id=? AND status='UNKNOWN'", (now, RESERVATION))

if job['status'] == 'RECONCILING':
    job.setdefault('reconciliation_history', []).append({
        'at': now, 'from_status': 'RECONCILING', 'from_error': job.get('error'),
        'decision': 'NOT_DISPATCHED', 'reservation_id': RESERVATION, 'run_id': RUN_ID,
        'evidence_ref': str(EVIDENCE.relative_to(ROOT)),
    })
    job.update(status='FAILED', updated_at=now,
        error='LOCAL_CONTRACT_MISSING_NOT_DISPATCHED: 已核对为规划结构文件缺失，未发出上游请求；修复后可明确重新发起')
    repo.replace(job, job['version'])
else:
    assert any(event.get('reservation_id') == RESERVATION and event.get('decision') == 'NOT_DISPATCHED'
               for event in job.get('reconciliation_history', []))

current = repo.get('planning:current')
with sqlite3.connect(f'file:{ledger}?mode=ro', uri=True) as conn:
    status = conn.execute('SELECT status FROM reservations WHERE id=?', (RESERVATION,)).fetchone()[0]
    calls = conn.execute('SELECT calls FROM budget WHERE name=?', ('zhijuan-workflow-20260922',)).fetchone()[0]
    pending = conn.execute("SELECT id FROM reservations WHERE status IN ('UNKNOWN','RESERVED') ORDER BY id").fetchall()
report = {'status': 'RECONCILED_NOT_DISPATCHED', 'reservation_id': RESERVATION,
          'reservation_status': status, 'job_id': JOB_ID, 'job_status': current['status'],
          'calls_counter_preserved': calls, 'historical_unknown_ids': [row[0] for row in pending],
          'model_replays': 0, 'new_outbox_events': 0, 'recorded_at': now,
          'evidence_ref': str(EVIDENCE.relative_to(ROOT))}
(OUT / 'planning-not-dispatched-reconciliation.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
