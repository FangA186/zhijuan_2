"""Clarify picture naming and print stroke weight through versioned public edits."""
import copy,json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.exam.question_service import QuestionService
from services.diagram_assets import save_diagram,ASSET_DIR
from services.workbench.native_effective_slot import effective_native_slot
from services.exam.student_revision import validate_student_edit
from services.exam.template_generation import reference_text_for_originality
out=Path(__file__).parent;r=PostgresJobRepository();sid='f3f83dce-915c-50e5-962d-b1e67967f48b';j=r.get_by_job_id('6ab5f385-ad54-4767-b1ff-2631a685108c');rows=r.results(j['job_id']);prepared=[]
def line(points):return {'type':'polyline','panel':0,'points':points}
def spec(w,h,e):return {'kind':'scientific','family':'illustration','width':w,'height':h,'panel_count':1,'elements':e}
new={
 'q11':spec(256,256,[{'type':'ellipse','panel':0,'box':[105,30,151,76]},line([[128,76],[128,155]]),line([[70,125],[128,95],[186,125]]),line([[80,225],[128,155],[176,225]])]),
 'q12':spec(337,195,[line([[30,160],[110,45],[180,160]]),line([[140,160],[235,25],[306,160]]),line([[30,160],[306,160]])]),
 'q13':spec(256,256,[line([[170,30],[131,25],[94,40],[64,70],[48,107],[49,150],[67,186],[100,216],[140,230],[180,223],[152,215],[128,195],[110,167],[103,131],[108,95],[124,64],[146,42],[170,30]])])}
for row in rows:
 if row['slot_id'] not in {'slot_005','slot_006','slot_007','slot_008','slot_009'}:continue
 c=copy.deepcopy(row['candidate'])
 def visit(q):
  for i,b in enumerate(q['prompt']):
   if b['type']!='asset':continue
   s=json.loads((ASSET_DIR/(b['asset_id']+'.json')).read_text())['spec']
   if q['local_id'] in new:s=new[q['local_id']]
   elif s['width']>=500:
    s=copy.deepcopy(s);s['width']=round(s['width']/2);s['height']=round(s['height']/2)
    for e in s['elements']:
     if e['type']=='text':continue
     if 'points' in e:e['points']=[[max(8,x/2),max(8,y/2)] for x,y in e['points']]
     if 'box' in e:e['box']=[max(8,v/2) for v in e['box']]
   q['prompt'][i]=save_diagram(s)
  if q['local_id'] in new:q['prompt'][-1]={'type':'text','text':'（     ）'}
  if q['local_id']=='q10':q['prompt'][-1]={'type':'text','text':'（     ）'}
  if q['local_id']=='q05.1':q['prompt'][0]['text']='看图，把合适汉字的序号填入括号。'
  for child in q['children']:visit(child)
 visit(c['public']);slot=effective_native_slot(j,next(x for x in j['slots'] if x['slot_id']==row['slot_id']),r)
 slot.update(spec_revision=j['spec_revision'],plan_revision=j['revision'])
 check=validate_student_edit(c,slot,j['spec_snapshot'],'diagnostic:pictures',[x['candidate']['public'] for x in rows if x['slot_id']!=row['slot_id']],reference_text_for_originality(j['spec_snapshot']))
 assert check['overall_status']=='REVIEW';prepared.append((row,c));print(row['slot_id'],'VALIDATED')
(out/'chinese-picture-edits.json').write_text(json.dumps([c for _,c in prepared],ensure_ascii=False,indent=2))
receipts=[]
for row,c in prepared:
 current=QuestionService.get_candidate(c['public']['local_id'],sid)
 if current['public']==c['public']:continue
 saved=QuestionService.update_candidate(c,sid,if_match=current['edit_revision']);receipts.append({'slot_id':row['slot_id'],'edit_revision':saved['edit_revision']})
 (out/'chinese-picture-revisions.json').write_text(json.dumps(receipts,indent=2))
