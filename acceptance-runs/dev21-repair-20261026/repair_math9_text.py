"""Shorten only proven overflowing question components via append-only result revisions."""
import copy,json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.exam.question_service import QuestionService
from services.workbench.native_effective_slot import effective_native_slot
from services.exam.student_revision import validate_student_edit
from services.exam.template_generation import reference_text_for_originality
r=PostgresJobRepository();sid='0a541003-528a-5507-ac83-2b9c2d27ffdc';j=r.get_by_job_id('e3fb76cd-ab9e-4795-a1d1-ddd4bf5b8f7f');rows=r.results(j['job_id']);records=[]
replacements={
 'q10':{'直径是连接圆外两点的线段':'直径连接圆外两点','连接圆上两点的线段是切线':'圆上两点连线是切线','切线与圆有两个公共点':'切线与圆有两交点'},
 'q18':{'从1、2、3中先后抽取两数（不放回），用列表法列出等可能结果；两数之和为4的概率是____。':'从1、2、3中随机不放回取两数，和为4的概率是____。'},
 'q19':{'袋中有2个红球和1个白球，随机摸1球后放回，连续摸两次，恰有1次摸到白球的概率为____。':'2红1白共3球仅颜色不同，随机有放回摸两次，恰一次白球的概率为____。'},
}
for row in rows:
 local=row['candidate']['public']['local_id']
 if local not in replacements:continue
 candidate=copy.deepcopy(row['candidate']);q=candidate['public'];changes=[]
 blocks=q['prompt']+[b for o in q['options'] for b in o['content']]
 for block in blocks:
  old=block.get('text');new=replacements[local].get(old)
  if new:changes.append({'before':old,'after':new});block['text']=new
 if not changes:continue
 slot=effective_native_slot(j,next(s for s in j['slots'] if s['slot_id']==row['slot_id']),r)
 slot.update(spec_revision=j['spec_revision'],plan_revision=j['revision'])
 report=validate_student_edit(candidate,slot,j['spec_snapshot'],'diagnostic:edit',
  [x['candidate']['public'] for x in rows if x['slot_id']!=row['slot_id']],reference_text_for_originality(j['spec_snapshot']))
 current=next(c for c in QuestionService.list_candidates(sid) if c['public']['local_id']==local)
 saved=QuestionService.update_candidate(candidate,sid,if_match=current['edit_revision'])
 records.append({'slot_id':row['slot_id'],'changes':changes,'saved_revision':saved['edit_revision'],'validation':report['overall_status']})
 Path(__file__).with_name('math9-text-edits.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
 print(local,'SAVED')
