"""Apply authorized bounded repairs via the versioned public question edit service."""
import json
from pathlib import Path
from services.api.settings import settings
from services.exam.question_service import QuestionService
from services.api.repositories import PostgresJobRepository
from services.exam.question_revisions import content_hash
out=Path(__file__).parent;sid='3b086e6a-517f-5f57-b2c1-39454ba2e1bf';repo=PostgresJobRepository()
job=repo.get_by_job_id('cce23af4-b23e-4791-82e1-b72b27718247')
before={r['slot_id']:content_hash(r['candidate']) for r in repo.results(job['job_id'])}
(out/'geo-result-hashes-before.json').write_text(json.dumps(before,indent=2))
receipts=[]
for edit in json.loads((out/'geo-edits.json').read_text()):
 assert edit['validation']=='REVIEW'
 current=next(c for c in QuestionService.list_candidates(sid) if c['public']['local_id']==edit['local_id'])
 if current['public']==edit['candidate']['public']:
  receipts.append({'slot_id':edit['slot_id'],'already_applied':True});continue
 saved=QuestionService.update_candidate(edit['candidate'],sid,if_match=current['edit_revision'])
 assert saved['public']==edit['candidate']['public']
 receipts.append({'slot_id':edit['slot_id'],'saved':True,'edit_revision':saved['edit_revision']})
 (out/'geo-edit-receipts.json').write_text(json.dumps(receipts,indent=2))
after={r['slot_id']:content_hash(r['candidate']) for r in repo.results(job['job_id'])}
changed=[k for k in before if before[k]!=after[k]]
assert set(changed)<={'slot_008','slot_010','slot_012'}
(out/'geo-result-preservation.json').write_text(json.dumps({'changed':changed,'unchanged':[k for k in before if before[k]==after[k]]},indent=2))
print(receipts)
