import json,urllib.request
from pathlib import Path
out=Path(__file__).parent
tid='5ab9651c-a256-4552-acfc-868e13f796cb'
x=json.load(urllib.request.urlopen(f'http://127.0.0.1:8018/v1/exams/template-documents/{tid}/draft'))
r={'template_id':tid,'draft_version':x['draft_version'],'sections':[{'id':s['id'],'material_ids':[m['id'] for m in s['materials']],'questions':[{'id':q['id'],'material_ids':q['material_ids']} for q in s['questions']]} for s in x['document']['sections']],'missing_associations':15,'browser_material_reference_buttons':0,'result':'FAIL','notes':'Source count/text completeness passes, but actual AI output does not associate questions with the 2 reading materials. Long draft not edited or confirmed.'}
(out/'long-material-association-initial.json').write_text(json.dumps(r,ensure_ascii=False,indent=2));print('failure evidence saved; draft',x['draft_version'])
