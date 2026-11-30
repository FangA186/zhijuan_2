"""Read-only status evidence; no raw model content, secrets or reasoning."""
import json
import sys
from pathlib import Path
import httpx
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
OUT = Path(__file__).resolve().parent
r = PostgresJobRepository()
c = httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False)
input_name = sys.argv[1] if len(sys.argv) > 1 else 'matrix.json'
rows = json.loads((OUT/input_name).read_text())
for case in rows:
    s = c.get('/v1/workbench/sessions/'+case['session_id']).json()
    task = s.get('task') or {}
    raw = r.get_by_job_id(task.get('id')) if task.get('id') else {}
    case['task'] = {k: task.get(k) for k in ('id','status','stage','run_id','error_code','feedback')}
    case['diagnostics'] = {k: raw.get(k) for k in ('error','error_code','hermes_native_status','hermes_output_valid','native_parser_capability')}
    case['structure_present'] = bool(s.get('structure'))
    case['native_status'] = (s.get('native_layout') or {}).get('status')
    print(case['case'],task.get('status'),task.get('stage'),case['diagnostics']['error'])
(OUT/('observations.json' if input_name == 'matrix.json' else Path(input_name).stem + '-observations.json')).write_text(json.dumps(rows,ensure_ascii=False,indent=2))
