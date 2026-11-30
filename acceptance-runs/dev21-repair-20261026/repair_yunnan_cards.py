"""Keep generated topics; rewrite fragments into complete source-bound card fields."""
import json,shutil
from pathlib import Path
from services.api.settings import settings
from services.exam.question_service import QuestionService
r=Path(__file__).parent;sid='4b2e0aa7-7229-5295-8274-9a63b08f084a'
prior=json.loads((r/'yunnan-material-card-revisions.json').read_text()) if (r/'yunnan-material-card-revisions.json').exists() else []
if not prior:shutil.copytree(r/'yunnan-current-pages',r/'yunnan-before-card-quality-pages',dirs_exist_ok=True)
for ext in ([] if prior else ['docx','pdf']):shutil.copy2(r/f'yunnan-current-学生试卷.{ext}',r/f'yunnan-before-card-quality.{ext}')
changes={
'q25':['古巷新生 文化传承','某镇开展“古巷新生”行动，请阅读三个实践片段。','手艺传承片段','标题：','镇上的竹编匠人','开设体验课堂，邀请','学生动手学编竹篮，','并讲述老技艺的故事。','孩子们拍摄制作过程，','整理成图文，向更多人','介绍家乡传统手艺。','文明生活片段','标题：','邻里节活动中，','大家议定文明公约，','倡导尊老互助、诚实','守信。社区组织青年','探访独居老人，及时','兑现志愿服务承诺，','送温暖','创新传播片段','标题：','青年团队为','老戏曲拍短视频，','保留特色唱腔故事，','运用数字技术展示，','让更多年轻人愿意','了解传承地方文化。','分别拟一个标题，并说明各片段体现的文化建设要求。'],
'q27':['依法参与 共建社区','某校开展“文明停车我参与”实践活动，具体安排如下：','行动一','行动二','同学调查校园周边共享单车停放情况，','发现乱停问题后，通过政务平台如实反映，','并提出完善停放区域标识的合理建议。','学校邀请社区工作人员讲解停车规则，','同学们学习有关规定，自觉规范停车，','并提醒身边的人文明用车。','结合两项行动，说明怎样守法并依法表达意见。'],
'q28.1':['任务一：共绘强国蓝图','同学们围绕国家发展目标和实现路径，整理了两组资料。','目标','我国分两步推进现代化建设','阶段一','到2035年，','基本实现社会主义现代化。','此后建成现代化','强国。','道路','实现发展目标需要接续奋斗，','坚持中国共产党的领导，','凝聚全国各族人民力量，','将个人追求融入国家发展。','实干筑梦。','概括两步走目标（4分），说明实现路径（4分）。'],
'q28.3':['任务三：助力家乡发展','河湾市推进老城更新，居民围绕改善发展环境、增加就业和完善服务提出建议。','请结合改革开放知识，完成家乡发展行动卡。（8分）','家乡发展行动卡','“挑战区”','请从以下六个方面任选一项，指出家乡发展中的具体问题。','◎营商环境 ◎就业','◎产业结构','◎公共服务','◎生态保护','◎科技创新','具体问题：','“行动区”','针对所选问题，提出三条具体可行的改进建议，体现改革创新和共享发展要求。','结合实际作答。','改进建议：']}
receipts=prior
for name in ['q25','q27','q28']:
 candidates=QuestionService.list_candidates(sid);c=next(x for x in candidates if x['public']['order']=={'q25':25,'q27':30,'q28':31}[name])
 if any(x['local_id']==c['public']['local_id'] for x in receipts):continue
 rev=c['edit_revision'];q=c['public']
 if name=='q28':
  targets=[(q['children'][0],changes['q28.1']),(q['children'][2],changes['q28.3'])]
 else:targets=[(q,changes[name])]
 for target,texts in targets:
  for b,t in zip(target['prompt'],texts,strict=True):b['text']=t
 if name=='q25':
  for child in q['children']:
   child['prompt'][0]['text']='标题：';child['prompt'][1]['text']='启示：'
 saved=QuestionService.update_candidate(c,sid,if_match=rev);receipts.append({'local_id':q['local_id'],'edit_revision':saved['edit_revision']})
 (r/'yunnan-material-card-revisions.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2))
print(receipts)
