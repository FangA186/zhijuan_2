"""Keep coordinate point markers distinct from enlarged print labels in four options."""
import json
from pathlib import Path
from services.api.settings import settings
from services.exam.question_service import QuestionService
from services.diagram_assets import ASSET_DIR,save_diagram
sid='0a541003-528a-5507-ac83-2b9c2d27ffdc';c=next(x for x in QuestionService.list_candidates(sid) if x['public']['local_id']=='q09');changes=[]
for option in c['public']['options']:
 block=option['content'][0];old=block['asset_id'];spec=json.loads((ASSET_DIR/(old+'.json')).read_text())['spec']
 for e in spec['elements']:
  if e['type']=='ellipse':
   x=(e['box'][0]+e['box'][2])/2;y=(e['box'][1]+e['box'][3])/2;e['box']=[x-10,y-10,x+10,y+10]
  elif e['type']=='text':
   if e['text']=='P′':e['x']+=35
   elif e['text'] in ['4','2','−2','−4'] and e['x'] in [282,288]:e['x']=320
   elif e['text']=='O':e['x']=310
   elif e['text']=='x':e['x']=530
   elif e['text']=='y':e['x']=250
 replacement=save_diagram(spec);block.update(replacement);changes.append({'option':option['id'],'before':old,'after':replacement['asset_id']})
saved=QuestionService.update_candidate(c,sid,if_match=c['edit_revision'])
Path(__file__).with_name('math9-point-label-edits.json').write_text(json.dumps({'changes':changes,'revision':saved['edit_revision']},indent=2));print('SAVED')
