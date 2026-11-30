"""Separate point/origin labels at the actual post-caption, source-visible print size."""
import json
from pathlib import Path
from io import BytesIO
from PIL import Image
from services.api.settings import settings
from services.exam.question_service import QuestionService
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_option_group_render import render_option_group
from services.reference_layout.native_graphic_geometry import bounds
from services.diagram_assets import ASSET_DIR,save_diagram,load_native_diagram_png
out=Path(__file__).parent;sid='0a541003-528a-5507-ac83-2b9c2d27ffdc';c=next(x for x in QuestionService.list_candidates(sid) if x['public']['local_id']=='q09')
for o in c['public']['options']:
 b=o['content'][0];spec=json.loads((ASSET_DIR/(b['asset_id']+'.json')).read_text())['spec']
 oy=next(e['points'][0][1] for e in spec['elements'] if e['type']=='arrow' and e['points'][0][1]==e['points'][1][1]);ox=279
 dot=next(e['box'] for e in spec['elements'] if e['type']=='ellipse');cx=(dot[0]+dot[2])/2;cy=(dot[1]+dot[3])/2
 for e in spec['elements']:
  if e['type']!='text':continue
  center={'O':(ox-40,oy-35),'P′':(cx+90,cy+(30 if o['id'] in 'AB' else -25)),'x':(548,oy+2)}.get(e['text'])
  if center:
   box=bounds(e);e['x']+=round(center[0]-(box[0]+box[2])/2);e['y']+=round(center[1]-(box[1]+box[3])/2)
 b.update(save_diagram(spec))
r=PostgresJobRepository();s=WorkbenchRepository(r).get(sid);j=r.get_by_job_id(s['state']['workflow']['generation_job_id']);ctx,raw=native_render_context(s,j,r.results(j['job_id']));e=next(x for x in ctx['native_template']['manifest']['entries'] if x['paragraph_id']=='xml-p26');rid,sels=next(iter(e['images'].items()));blocks={sel:o['content'][0] for sel,o in zip(sels,c['public']['options'],strict=True)}
image=render_option_group(raw,source_tree(raw)[1]['xml-p26'],rid,sels,lambda sel,kind:blocks[sel],load_native_diagram_png);im=Image.open(BytesIO(image)).convert('RGBA');Image.alpha_composite(Image.new('RGBA',im.size,'white'),im).save(out/'math9-window-label-preview.png')
(out/'math9-window-label-candidate.json').write_text(json.dumps(c,ensure_ascii=False,indent=2));print('Prepared')
