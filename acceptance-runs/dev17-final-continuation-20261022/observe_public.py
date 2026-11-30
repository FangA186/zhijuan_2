"""Record only the safe workbench projection and public-stream metrics."""
import hashlib,json,time
from datetime import datetime,timezone
from pathlib import Path
import httpx
url='http://127.0.0.1:8000/v1/workbench/sessions/0bda5b49-128a-58fc-ae63-612936d9509e'
out=Path(__file__).with_name('public-stream-observations.jsonl')
last=None
with httpx.Client(trust_env=False,timeout=20) as client:
    for _ in range(150):
        value=client.get(url).json()
        display=value.get('generation_display') or {}
        stream=display.get('stream') or {}
        row={'observed_at':datetime.now(timezone.utc).isoformat(),'version':value.get('version'),
             'task':value.get('task'),'completed_count':len(display.get('completed',[])),
             'failed_numbers':display.get('failed_numbers'),
             'stream':{k:v for k,v in stream.items() if k!='preview'},
             'preview_hash':hashlib.sha256(stream.get('preview','').encode()).hexdigest()}
        if row['stream']!=last:
            with out.open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
            print(json.dumps({'completed':row['completed_count'],'status':(row['task'] or {}).get('status'),'public_chars':stream.get('public_chars'),'number':stream.get('number')},ensure_ascii=False),flush=True)
            last=row['stream']
        if not stream and (value.get('task') or {}).get('status') in ('COMPLETED','PARTIAL_FAILED','FAILED','RECONCILING'):break
        time.sleep(4)
