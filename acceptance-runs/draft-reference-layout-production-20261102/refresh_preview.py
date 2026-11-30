"""HTTP preparation only; GUI verification remains pending the user's Mac unlock."""
import json
import urllib.request
from pathlib import Path
sid='7d194647-93a7-559a-8f5c-3d53af3c348d'
base='http://localhost:8000/v1/workbench/sessions/'+sid
state=json.load(urllib.request.urlopen(base))
body={'target_version':state['version']}
request=urllib.request.Request(base+'/layout-jobs/101b5743-5d94-4ec2-9f21-c3f6edc9fc85/rebuild',
    data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Idempotency-Key':'layout-preview-current-renderer-20261102'},method='POST')
with urllib.request.urlopen(request) as response:result=json.load(response)
Path(__file__).with_name('current-preview-job.json').write_text(json.dumps({'job_id':result['job_id'],'session_id':sid},indent=2))
print('HTTP rebuild accepted',result['job_id'])
