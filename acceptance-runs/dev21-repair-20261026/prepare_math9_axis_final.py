"""Place numeric labels on exact ticks and separate origin/point labels at print size."""
import json
from pathlib import Path
from PIL import Image
from io import BytesIO
from services.api.settings import settings
from services.exam.question_service import QuestionService
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_option_group_render import render_option_group
from services.reference_layout.native_graphic_geometry import bounds
from services.diagram_assets import ASSET_DIR,save_diagram,load_native_diagram_png
out=Path(__file__).parent;sid='0a541003-528a-5507-ac83-2b9c2d27ffdc';candidate=next(x for x in QuestionService.list_candidates(sid) if x['public']['local_id']=='q09')
for option in candidate['public']['options']:
 b=option['content'][0];spec=json.loads((ASSET_DIR/(b['asset_id']+'.json')).read_text())['spec']
 axis=next(e for e in spec['elements'] if e['type']=='arrow' and e['points'][0][1]==e['points'][1][1]);oy=axis['points'][0][1];ox=279
 xticks=[e for e in spec['elements'] if e['type']=='line' and e['points'][0][0]==e['points'][1][0] and all(abs(p[1]-oy)<=8 for p in e['points'])]
 step=min(e['points'][0][0]-ox for e in xticks if e['points'][0][0]>ox);assert step==40
 px=ox+(150 if option['id'] in 'AC' else -150);py=oy+(80 if option['id'] in 'AB' else -80)
 for e in xticks:
  for point in e['points']:point[0]=ox+(point[0]-ox)*1.25
 for e in spec['elements']:
  if e['type']=='ellipse':e['box']=[px-10,py-10,px+10,py+10]
  if e['type']!='text':continue
  label=e['text'];center=None
  if label in ['−4','−2','2','4']:
   value=int(label.replace('−','-'))
   center=(ox+45,oy-value*40) if e['x']==320 else (ox+value*50,oy+40)
  elif label=='O':center=(ox-28,oy+30)
  elif label=='P′':center=(px+60,py+(30 if option['id'] in 'AB' else -25))
  elif label=='x':center=(530,oy+2)
  elif label=='y':center=(ox-25,50)
  if center:
   box=bounds(e);e['x']+=round(center[0]-(box[0]+box[2])/2);e['y']+=round(center[1]-(box[1]+box[3])/2)
 b.update(save_diagram(spec))
r=PostgresJobRepository();s=WorkbenchRepository(r).get(sid);j=r.get_by_job_id(s['state']['workflow']['generation_job_id']);ctx,source=native_render_context(s,j,r.results(j['job_id']));entry=next(e for e in ctx['native_template']['manifest']['entries'] if e['paragraph_id']=='xml-p26');rid,selectors=next(iter(entry['images'].items()));blocks={sel:o['content'][0] for sel,o in zip(selectors,candidate['public']['options'],strict=True)}
raw=render_option_group(source,source_tree(source)[1]['xml-p26'],rid,selectors,lambda sel,kind:blocks[sel],load_native_diagram_png)
im=Image.open(BytesIO(raw)).convert('RGBA');Image.alpha_composite(Image.new('RGBA',im.size,'white'),im).save(out/'math9-axis-final-preview.png')
(out/'math9-axis-final-candidate.json').write_text(json.dumps(candidate,ensure_ascii=False,indent=2));print('Prepared exact coordinates, not applied')
