"""Correct one diagram label and one unsupported figure reference, retaining old assets."""
import copy,json
from pathlib import Path
from services.api.settings import settings
from services.exam.question_service import QuestionService
from services.diagram_assets import ASSET_DIR,save_diagram
sid='3b086e6a-517f-5f57-b2c1-39454ba2e1bf';receipts=[]
for old in QuestionService.list_candidates(sid):
 candidate=copy.deepcopy(old);q=candidate['public'];changes=[]
 if q['local_id']=='q10':
  for block in q['prompt']:
   if block['type']!='asset':continue
   metadata=json.loads((ASSET_DIR/(block['asset_id']+'.json')).read_text())
   spec=metadata['spec'];changed=False
   for element in spec.get('elements',[]):
    if element.get('text')=='地势分层图':element['text']='等高线地形图';changed=True
   if changed:
    replacement=save_diagram(spec);changes.append({'old_asset_id':block['asset_id'],'new_asset_id':replacement['asset_id']})
    block.update(replacement)
 if q['local_id']=='q35':
  for child in q['children']:
   for b in child['prompt']:
    if b.get('text')=='图中相邻两条等高线的高差为____米。':
     changes.append({'old_text':b['text'],'new_text':'资料所示等高距为____米。'});b['text']='资料所示等高距为____米。'
 if changes:
  saved=QuestionService.update_candidate(candidate,sid,if_match=old['edit_revision'])
  receipts.append({'local_id':q['local_id'],'changes':changes,'revision':saved['edit_revision']})
  Path(__file__).with_name('geo-label-edits.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2));print(q['local_id'],'SAVED')
