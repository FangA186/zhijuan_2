"""Versioned public-only corrections; preserve every old candidate and external run."""
import json
from pathlib import Path
from services.api.settings import settings
from services.exam.question_service import QuestionService
from services.api.repositories import PostgresJobRepository
from services.exam.question_revisions import content_hash
out=Path(__file__).parent;sid='f3f83dce-915c-50e5-962d-b1e67967f48b';repo=PostgresJobRepository()
jid='6ab5f385-ad54-4767-b1ff-2631a685108c'
before={r['slot_id']:content_hash(r['candidate']) for r in repo.results(jid)}
if not (out/'chinese-result-hashes-before.json').exists():
 (out/'chinese-result-hashes-before.json').write_text(json.dumps(before,indent=2))
edits=json.loads((out/'chinese-edits.json').read_text());assert all(e['validation']=='REVIEW' for e in edits)
receipts=[]
for edit in edits:
 current=next(c for c in QuestionService.list_candidates(sid) if c['public']['local_id']==edit['candidate']['public']['local_id'])
 if current['public']==edit['candidate']['public']:
  receipts.append({'slot_id':edit['slot_id'],'already_applied':True});continue
 saved=QuestionService.update_candidate(edit['candidate'],sid,if_match=current['edit_revision'])
 assert saved['public']==edit['candidate']['public']
 receipts.append({'slot_id':edit['slot_id'],'saved':True,'edit_revision':saved['edit_revision']})
 (out/'chinese-edit-receipts.json').write_text(json.dumps(receipts,indent=2))
after={r['slot_id']:content_hash(r['candidate']) for r in repo.results(jid)}
changed=[k for k in before if before[k]!=after[k]]
assert set(changed)<=set(e['slot_id'] for e in edits)
(out/'chinese-result-preservation.json').write_text(json.dumps({'changed':changed,'unchanged':[k for k in before if before[k]==after[k]]},indent=2))
print('Versioned public edits saved:',len(changed))
