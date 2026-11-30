"""Prepare legible option ticks without changing coordinates represented by the drawing."""
import copy,json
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
from services.diagram_assets import ASSET_DIR,save_diagram,load_native_diagram_png
out=Path(__file__).parent;sid='0a541003-528a-5507-ac83-2b9c2d27ffdc';candidate=next(x for x in QuestionService.list_candidates(sid) if x['public']['local_id']=='q09')
for option in candidate['public']['options']:
 b=option['content'][0];spec=json.loads((ASSET_DIR/(b['asset_id']+'.json')).read_text())['spec']
 axis=next(e for e in spec['elements'] if e['type']=='arrow' and e['points'][0][1]==e['points'][1][1]);oy=axis['points'][0][1];ox=279
 cx=None
 for e in spec['elements']:
  if e['type']=='ellipse':
   cx=ox+(((e['box'][0]+e['box'][2])/2)-ox)*1.25
   e['box'][0]=cx-10;e['box'][2]=cx+10
  elif e['type']=='line' and e['points'][0][0]==e['points'][1][0] and all(abs(p[1]-oy)<=8 for p in e['points']):
   for point in e['points']:point[0]=ox+(point[0]-ox)*1.25
  elif e['type']=='text' and e['text'] in ['−4','−2','2','4'] and e['x']!=320:
   e['x']=ox+(e['x']-ox)*1.25
 for e in spec['elements']:
  if e['type']=='text' and e['text']=='P′':e['x']=cx+51
 b.update(save_diagram(spec))
repo=PostgresJobRepository();session=WorkbenchRepository(repo).get(sid);job=repo.get_by_job_id(session['state']['workflow']['generation_job_id']);ctx,source=native_render_context(session,job,repo.results(job['job_id']));entry=next(e for e in ctx['native_template']['manifest']['entries'] if e['paragraph_id']=='xml-p26');rid,selectors=next(iter(entry['images'].items()));blocks={s:o['content'][0] for s,o in zip(selectors,candidate['public']['options'],strict=True)}
raw=render_option_group(source,source_tree(source)[1]['xml-p26'],rid,selectors,lambda selector,kind:blocks[selector],load_native_diagram_png)
im=Image.open(BytesIO(raw)).convert('RGBA');Image.alpha_composite(Image.new('RGBA',im.size,'white'),im).save(out/'math9-axis-spacing-preview.png')
(out/'math9-axis-spacing-candidate.json').write_text(json.dumps(candidate,ensure_ascii=False,indent=2));print('Prepared, not applied')
