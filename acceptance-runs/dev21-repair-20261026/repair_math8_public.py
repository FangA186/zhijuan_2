"""Bounded public edits for capacity and frozen curriculum notation."""
import json
from pathlib import Path
from services.api.settings import settings
from services.exam.question_service import QuestionService
sid='2caa7e20-2390-566b-a36f-91e718a6bc4e';out=Path(__file__).parent;receipts=[]
for id in ['q02','q03','q07','q26']:
 c=QuestionService.get_candidate(id,sid);revision=c['edit_revision'];q=c['public']
 if id=='q02':
  values=['3<x<13','3≤x≤13','3<x≤13','3≤x<13']
 elif id=='q03':
  q['prompt'][0]['text']='点P到对称轴的距离为3，其对称点Q到该轴的距离为（ ）';values=['3','6','9','12']
 elif id=='q07':
  q['prompt'][0]['text']='图中方格边长相等，P关于l的对称点P′与P同高，P′位于l的（ ）';values=['左侧2格','右侧2格','左侧1格','右侧1格']
 else:
  q['prompt'][0]['text']='l为直河岸，A、B在同侧；A′是A关于l的对称点，A′B交l于P，A′B=10 km。';values=[]
 for option,text in zip(q['options'],values,strict=True):option['content'][0]['text']=text
 saved=QuestionService.update_candidate(c,sid,if_match=revision);receipts.append({'local_id':id,'edit_revision':saved['edit_revision']})
 (out/'math8-public-revisions.json').write_text(json.dumps(receipts,indent=2))
print(receipts)
