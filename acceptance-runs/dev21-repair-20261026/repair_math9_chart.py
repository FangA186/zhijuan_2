"""Correct malformed public bars and keep numeric labels inside the source visible image area."""
import json,copy
from pathlib import Path
from services.api.settings import settings
from services.exam.question_service import QuestionService
from services.diagram_assets import ASSET_DIR,save_diagram
sid='0a541003-528a-5507-ac83-2b9c2d27ffdc';c=next(x for x in QuestionService.list_candidates(sid) if x['public']['local_id']=='q15')
block=next(b for b in c['public']['prompt'] if b['type']=='asset');old=block['asset_id'];spec=json.loads((ASSET_DIR/(old+'.json')).read_text())['spec']
for e in spec['elements']:
 if e['type'] in ['line','arrow']:
  for point in e['points']:
   if point[1]==70:point[1]=130
   elif point[1]==210:point[1]=240
   elif point[1]==54:point[1]=110
  if e['points'] in [[[150,130],[210,350]],[[300,240],[360,350]],[[450,240],[510,350]]]:
   e['points'][1][0]=e['points'][0][0]
 if e['type']=='text':
  if e['text']=='圆心角/°':e['y']=90
  elif e['text']=='180':e['y']=120
  elif e['text']=='90':e['y']=230
replacement=save_diagram(spec);block.update(replacement)
saved=QuestionService.update_candidate(c,sid,if_match=c['edit_revision'])
Path(__file__).with_name('math9-chart-edit.json').write_text(json.dumps({'old_asset':old,'new_asset':replacement,'revision':saved['edit_revision']},ensure_ascii=False,indent=2))
print('SAVED',replacement['asset_id'])
