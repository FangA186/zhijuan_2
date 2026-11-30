"""Independent read-only revision history metadata from the acceptance database."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from services.api import settings  # Existing local runtime configuration; never emit values.
import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo

OUT = Path(__file__).resolve().parent
params = conninfo_to_dict(os.environ['DATABASE_URL'])
assert params.get('host') in {'127.0.0.1', 'localhost'}
params['dbname'] = 'zhijuan_dev08_acceptance_20260930'
with psycopg.connect(make_conninfo(**params)) as connection:
    connection.execute('SET TRANSACTION READ ONLY')
    db = connection.execute('SELECT current_database()').fetchone()[0]
    assert db == params['dbname']
    job = '3cd5357f-01b9-471c-8087-31c6bc6204b5'
    old = connection.execute('SELECT slot_id,revision,origin,content_hash FROM generation_job_result_revisions WHERE job_id=%s ORDER BY slot_id,revision', (job,)).fetchall()
    current = connection.execute("SELECT slot_id,revision,validation->'revision'->>'question_revision_id',validation->>'overall_status',validation->'blind_evidence' IS NULL OR validation->'blind_evidence'='null'::jsonb,validation ? 'reviewer_report' FROM generation_job_results WHERE job_id=%s ORDER BY slot_id", (job,)).fetchall()
result = {'executor': 'GPT-6-Astra', 'mode':'READ ONLY', 'database':db, 'job_id':job,
          'historical_revisions':[dict(zip(['slot_id','revision','origin','content_hash'],row)) for row in old],
          'current_results':[dict(zip(['slot_id','revision','question_revision_id','status','no_blind_evidence','has_reviewer_report'],row)) for row in current]}
assert any(r['revision'] >= 3 and r['no_blind_evidence'] for r in result['current_results'])
assert len(old) >= 3
result['status']='PASS'
(OUT/'pg-edit-history.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
