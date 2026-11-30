"""Append exact old proxy terminal evidence; never alter old reservation rows."""
import hashlib
import json
import sqlite3
import subprocess
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.hermes_adapter.adapter import HermesDeepSeekAdapter
from tools.live_budget_stream_receipts import write_terminal_observation
OUT=Path(__file__).resolve().parent
TARGETS={1187:'ef7a451f-58d0-45b4-b4af-6355c386dc19',1192:'80e213a1-960c-4da5-91c9-86448da290d6'}
raw=subprocess.run(['docker','logs','--since','2026-10-23T19:00:00Z','zhijuan-workflow-20260922-live-budget-proxy-1'],capture_output=True,text=True,check=True)
events={}
for line in (raw.stdout+'\n'+raw.stderr).splitlines():
    if not line.startswith('{"event": "responses_stream_unknown"'):continue
    row=json.loads(line)
    if row.get('reservation') in TARGETS:
        events.setdefault(row['reservation'],[]).append(row)
repo=PostgresJobRepository();adapter=HermesDeepSeekAdapter();evidence=[]
with sqlite3.connect('/tmp/zhijuan-workflow-20260922/budget/acceptance.sqlite') as db:
    db.row_factory=sqlite3.Row
    for rid,jid in TARGETS.items():
        rows=events.get(rid,[])
        assert len(rows)==1
        event=rows[0]
        assert event['terminal_event']=='response.failed' and event['protocol_errors']==0
        assert event['http_status']==200 and event['frames']>0
        job=repo.get_by_job_id(jid)
        response=adapter._template_parser_transport._request('GET','/v1/runs/'+job['hermes_run_id'])
        response.raise_for_status();native=response.json()
        assert native.get('run_id')==job['hermes_run_id'] and native.get('status')=='failed'
        before=dict(db.execute('select * from reservations where id=?',(rid,)).fetchone())
        assert before['task_ref']=='workbench-structure-'+jid and before['status']=='UNKNOWN'
        # Existing SQL helper uses tuple access; use a second cursor-free connection
        # row representation only for its immutable binding read.
        db.row_factory=None
        proof_hash=hashlib.sha256(json.dumps(event,sort_keys=True).encode()).hexdigest()
        write_terminal_observation(db,rid,{'terminal_event':'response.failed','finish_reason':'failed'},
            evidence_source='proxy_structured_log',evidence_hash=proof_hash)
        db.row_factory=sqlite3.Row
        after=dict(db.execute('select * from reservations where id=?',(rid,)).fetchone())
        assert before==after
        evidence.append({'job_id':jid,'run_id':job['hermes_run_id'],'reservation_id':rid,
            'native_status':native['status'],'terminal_event':'response.failed',
            'original_reservation_unchanged':True,'original_cost_status':before['status'],
            'safe_event_sha256':proof_hash})
(OUT/'imported-terminal-evidence.json').write_text(json.dumps(evidence,indent=2))
print(json.dumps(evidence))
