"""Read only public counters and the final structure summary for the authorized run."""
import json
from pathlib import Path
from urllib.request import urlopen
folder = Path(__file__).parent
sid = '6770cf87-6f61-524b-94a3-393a3f6c0f76'
data = json.load(urlopen(f'http://localhost:8000/v1/workbench/sessions/{sid}', timeout=8))
task = data['task']
assert task['id'] == json.loads((folder/'attempt.json').read_text())['job']
feedback = task.get('feedback') or {}
state = dict(status=task['status'],stage=task['stage'],code=task.get('error_code'),run_id=task.get('run_id'),
             files=len(data['files']),has_structure=bool(data.get('structure')),
             counts={k:feedback.get(k) for k in ('source_pages','received_chars','section_count','question_count','unresolved_count')})
print(json.dumps(state, ensure_ascii=False))
