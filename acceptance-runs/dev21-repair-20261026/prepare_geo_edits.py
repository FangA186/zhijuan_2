"""Prepare bounded public-only repairs; validate against frozen native slots before saving."""
import copy,json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.native_effective_slot import effective_native_slot
from services.exam.student_revision import validate_student_edit
from services.exam.template_generation import reference_text_for_originality
r=PostgresJobRepository();j=r.get_by_job_id('cce23af4-b23e-4791-82e1-b72b27718247');rows=r.results(j['job_id']);edits=[]
changes={
 'slot_008':{'读社区疏散图：':'社区疏散资料：'},
 'slot_010':{'读景区两图：':'景区资料：','导览图中的虚线表示':'资料中的虚线表示'},
 'slot_012':{'图上甲乙相距4厘米，按材料比例尺，实地距离为____千米；该图属____比':'图上两地相距4厘米，实地距离____千米；该比例尺用____式表示。'},
}
for row in rows:
 if row['slot_id'] not in changes:continue
 candidate=copy.deepcopy(row['candidate']);diff=[]
 def visit(q):
  for block in q['prompt']:
   if block['type']!='text':continue
   old=block['text'];new=old
   for a,b in changes[row['slot_id']].items():new=new.replace(a,b)
   if new!=old:diff.append({'local_id':q['local_id'],'before':old,'after':new});block['text']=new
  for child in q['children']:visit(child)
 visit(candidate['public'])
 slot=effective_native_slot(j,next(x for x in j['slots'] if x['slot_id']==row['slot_id']),r)
 slot.update(spec_revision=j['spec_revision'],plan_revision=j['revision'])
 try:
  report=validate_student_edit(candidate,slot,j['spec_snapshot'],'diagnostic:edit',
   [x['candidate']['public'] for x in rows if x['slot_id']!=row['slot_id']],reference_text_for_originality(j['spec_snapshot']))
  status=report['overall_status']
 except Exception as e:status=str(e)
 edits.append({'slot_id':row['slot_id'],'local_id':candidate['public']['local_id'],'changes':diff,'validation':status,'candidate':candidate})
 print(row['slot_id'],status,diff)
Path(__file__).with_name('geo-edits.json').write_text(json.dumps(edits,ensure_ascii=False,indent=2))
