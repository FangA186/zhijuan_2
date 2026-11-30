"""Read safe job metadata once; no output streams or mutations."""
import json
from pathlib import Path
import sys
import urllib.request

kind, spec, filename = sys.argv[1:]
assert kind in {'planning','generation'}
url=f'http://127.0.0.1:8018/v1/exams/current/{kind}-jobs/current'
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open(url,timeout=20) as response:
    value=json.load(response)
assert value['spec_revision']==int(spec),(value['spec_revision'],spec)
keys=('job_id','status','spec_revision','revision','version','error','usage','tokens_used','tokens_used_known','usage_status')
record={k:value.get(k) for k in keys}
record['slots']=[{k:s.get(k) for k in ('slot_id','status','kind','score_x100')} for s in value.get('slots',[])]
record['executor']='GPT-6-Astra'
path=Path(__file__).resolve().parent/filename
assert path.parent==Path(__file__).resolve().parent and path.suffix=='.json'
path.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(record,ensure_ascii=False))
