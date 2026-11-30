"""Read final phase outcomes without exposing model bodies or private reasoning."""
import json
from pathlib import Path
from datetime import datetime, timezone
import httpx
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
OUT = Path(__file__).resolve().parent
repo = PostgresJobRepository()
rows = []
with httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False) as client:
    for case in json.loads((OUT/'scoped-matrix.json').read_text()):
        s = client.get('/v1/workbench/sessions/'+case['session_id']).json()
        layout = s.get('reference_layout') or {}
        pages = (layout.get('layout') or {}).get('pages', [])
        with repo.psycopg.connect(repo.dsn) as db:
            history = db.execute("select snapshot from generation_jobs where snapshot->>'workbench_session_id'=%s or snapshot->>'session_id'=%s or snapshot->>'target_exam_id'=%s or snapshot->>'exam_id'=%s", (case['session_id'], case['session_id'], s['exam_id'], s['exam_id'])).fetchall()
        row = {'case': case['case'], 'session_id': case['session_id'],
               'stages': s.get('processing_stages'),
               'guidance_stage': (s.get('guidance') or {}).get('stage'),
               'guidance_label': (s.get('guidance') or {}).get('status_label'),
               'layout_status': layout.get('status'), 'layout_pages': len(pages),
               'layout_elements': sum(len(page.get('elements', [])) for page in pages),
               'bound_questions': len(layout.get('question_bindings', [])),
               'generated_files': [{'id': f['id'], 'kind': f.get('kind'), 'status': f.get('status')} for f in s.get('files', []) if f.get('kind') == 'generated'],
               'jobs': [{k: r[0].get(k) for k in ('job_id','job_kind','native_bootstrap','status','error_code','native_rejection_diagnostic','run_id','hermes_run_id')} for r in history]}
        rows.append(row)
        print(case['case'], row['guidance_stage'], row['guidance_label'], [(j['job_kind'], j['status']) for j in row['jobs']])
(OUT/'final-outcomes.json').write_text(json.dumps({'observed_at': datetime.now(timezone.utc).isoformat(), 'cases': rows}, ensure_ascii=False, indent=2))
