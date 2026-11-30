"""Versioned corrections from page and subject review; retain prior candidates/assets."""
import json
from pathlib import Path
from services.api.settings import settings
from services.exam.question_service import QuestionService
from services.diagram_assets import ASSET_DIR,save_diagram
sid='0a541003-528a-5507-ac83-2b9c2d27ffdc';receipts=[]
for c in QuestionService.list_candidates(sid):
 q=c['public'];changes=[]
 if q['local_id']=='q22':
  for b in q['prompt']:
   if b.get('text')=='平面直角坐标系中，点A（3，−4），以C（−1，2）为圆心、半径5的圆记作⊙C。':
    old=b['text'];b['text']='点A（3，−4）关于原点的对称点为A′。以C（−1，2）为圆心、半径5作⊙C。';changes.append({'before':old,'after':b['text']})
 if q['local_id'] in ['q24','q35','q38']:
  for b in q['prompt']:
   if b['type']!='asset':continue
   old=b['asset_id'];spec=json.loads((ASSET_DIR/(old+'.json')).read_text())['spec']
   changed=False
   for e in spec['elements']:
    if e['type']!='text':continue
    targets={'q24':{'y/m':125},'q35':{'y':100,'C:y=0.5x²':120,'l:y=x+4':160},'q38':{'y':90}}
    if e['text'] in targets[q['local_id']]:
     e['y']=targets[q['local_id']][e['text']];changed=True
   if changed:
    new=save_diagram(spec);b.update(new);changes.append({'old_asset':old,'new_asset':new['asset_id']})
 if changes:
  saved=QuestionService.update_candidate(c,sid,if_match=c['edit_revision']);receipts.append({'id':q['local_id'],'changes':changes,'revision':saved['edit_revision']})
  Path(__file__).with_name('math9-review-edits.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2));print(q['local_id'],'SAVED')
