"""Bounded public quality corrections after the author job reaches terminal state."""
import json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.exam.question_service import QuestionService
sid='4b2e0aa7-7229-5295-8274-9a63b08f084a';r=Path(__file__).parent;repo=PostgresJobRepository();job=repo.get_by_job_id('366c2bec-f7cc-4d89-92f7-93bad7fb53a3')
assert job['status']=='COMPLETED','Do not edit an active author job'
assert not (r/'yunnan-public-quality-revisions.json').exists(),'Already applied; inspect rather than repeat'
receipts=[]
for number in [8,14,19]:
 row=next(x for x in repo.results(job['job_id']) if x['slot_id']==f'slot_{number:03d}');identifier=row['candidate']['public']['local_id']
 c=QuestionService.get_candidate(identifier,sid);revision=c['edit_revision'];q=c['public']
 if number==8:
  texts=['这些片段体现了','◆','同学主动为社区独居老人代购生活用品。','◆ 志愿者按约定时间送货上门，听取老人需求。','◆ 同学们关爱他人，认真兑现服务承诺。'];options=None
 elif number==14:
  texts=['小周立志投身乡村振兴。对此认识正确的是','以下观点中：','理想应融入国家发展','努力学习本领服务社会','只顾个人不必关心国家','实现理想只需空想'];options={'A':'①②','B':'①③','C':'②④','D':'③④'}
 else:
  texts=['某地依法检查餐馆并责令整改，店主及时配合。','店主应履行的义务是（ ）'];options={'A':'依法经营','B':'随意涨价','C':'拒绝检查','D':'逃避责任'}
 for block,text in zip(q['prompt'],texts,strict=True):block['text']=text
 if options:
  for option in q['options']:option['content'][0]['text']=options[option['id']]
 saved=QuestionService.update_candidate(c,sid,if_match=revision);receipts.append({'local_id':identifier,'edit_revision':saved['edit_revision'],'printed_number':number})
 (r/'yunnan-public-quality-revisions.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2))
print(receipts)
