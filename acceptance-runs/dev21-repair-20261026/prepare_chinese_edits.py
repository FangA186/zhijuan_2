"""Prepare public corrections with source containers intact; no database mutation."""
import copy,json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.native_effective_slot import effective_native_slot
from services.exam.student_revision import validate_student_edit
from services.exam.template_generation import reference_text_for_originality
from services.diagram_assets import save_diagram
from services.reference_layout.native_blank_grids import hanzi_grid_spec
out=Path(__file__).parent;r=PostgresJobRepository();j=r.get_by_job_id('6ab5f385-ad54-4767-b1ff-2631a685108c');rows=r.results(j['job_id'])
changes={
 'q01':['一年级语文基础练习','作答要求','请将学校和个人信息填入上方横线。','按照字母的先后顺序填空。','单韵母：（     ） o （     ）    i u ü'],
 'q02':['认真作答，把字母和汉字写端正、写清楚。','声母：b （   ） m （   ）   d （   ） n （   ）'],
 'q03':['建议用时60分钟，总分100分。','声母：g （   ） h   j （   ） x   z （   ） s'],
 'q04':['声母：zh （   ） sh （   ）   y （   ）'],
 'q10':['看图，在图下写出对应的汉字。',None,None],
 'q14':['拼一拼，把音节和汉字连起来。','mù','大'],
 'q15':['bā','木'],'q16':['tǔ','爸'],'q17':['dà','八'],'q18':['mā','妈'],'q19':['bà','土'],
 'q20':['读一读，选出正确答案的序号。','嘴巴张大读哪个韵母？'],
 'q21':['听声音用哪个部位？'],
 'q25':['给汉字找朋友，连成词语。','日','下'],'q26':['水','口'],'q27':['人','火'],'q28':['上','月'],
 'q29':['a      p      o      m      i      f      e      b'],
 'q29.1':['分一分，把字母送回家。','单韵母：（       ）（       ）（       ）（       ）'],
 'q29.2':['声    母：（       ）（       ）（       ）（       ）'],
 'q31':['读拼音，在田字格里写汉字。','mù',None],'q32':['dà',None],'q33':['bā',None],'q34':['tǔ',None],
 'q35':['背一背，按课文内容填空。','金木水（       ）土。'],'q36':['一二三（       ）五。'],'q37':['（ ）下左右。'],'q38':['口（       ）目手足。'],
 'q39':['识字卡','天　地　人，','山　川　日　月。','口　耳　目　手　足，','金　木　水　火　土。'],
 'q39.1':['读一读，想一想，完成练习。','这张识字卡共有（       ）行。'],
 'q39.2':['第二行中，天上的两种景物是（       ）和（       ）。'],
 'q39.3':['第三行中，听要用（       ），走路要用（       ）。'],
 'q39.4':['第四行中，最前和最后的字是（       ）和（       ）。'],
 'q43':['把下面的字母抄在四线格中。','书写时要占对格子。','o    e    a',None],
 'q44':['i    u    ü    a',None],'q45':['b    p    m',None],'q46':['d    t    n    l',None],
}
prepared=[]
for row in rows:
 c=copy.deepcopy(row['candidate']);diff=[]
 def visit(q):
  values=changes.get(q['local_id'])
  if values:
   assert len(values)==len(q['prompt'])
   for i,t in enumerate(values):
    if t is not None:
     assert q['prompt'][i]['type']=='text';q['prompt'][i]['text']=t
   if q['local_id'] in {'q31','q32','q33','q34'}:q['prompt'][-1]=save_diagram(hanzi_grid_spec())
   if q['local_id'] in {'q43','q44','q45','q46'}:
    syllables=values[-2].split();q['prompt'][-1]=save_diagram({'kind':'pinyin','syllables':syllables,'blank_count':len(syllables)})
   if q['local_id']=='q21':
    q['options'][0]['content'][0]['text']='口';q['options'][1]['content'][0]['text']='耳'
   diff.append(q['local_id'])
  for child in q['children']:visit(child)
 visit(c['public'])
 if not diff:continue
 slot=effective_native_slot(j,next(x for x in j['slots'] if x['slot_id']==row['slot_id']),r)
 slot.update(spec_revision=j['spec_revision'],plan_revision=j['revision'])
 try:
  result=validate_student_edit(c,slot,j['spec_snapshot'],'diagnostic:source-task-repair',[x['candidate']['public'] for x in rows if x['slot_id']!=row['slot_id']],reference_text_for_originality(j['spec_snapshot']))
  status=result['overall_status']
 except Exception as e:status=str(e)
 prepared.append({'slot_id':row['slot_id'],'changed':diff,'validation':status,'candidate':c});print(row['slot_id'],status)
(out/'chinese-edits.json').write_text(json.dumps(prepared,ensure_ascii=False,indent=2))
