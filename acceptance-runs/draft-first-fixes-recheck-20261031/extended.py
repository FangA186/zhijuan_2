from copy import deepcopy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import json
from docx import Document
from services.draft_first.input import _values
from services.draft_first.render_student import answer_sheet_docx
from services.draft_first.validation import validate_paper
from tests.test_draft_render import content
out=Path('acceptance-runs/draft-first-fixes-recheck-20261031')
material=SimpleNamespace(id='book',is_visible=True)
curriculum=SimpleNamespace(repo=SimpleNamespace(get_material_by_id=lambda _:material))
values={'title':'验收卷','purpose':'formal','duration_minutes':90,'region':'陕西省宝鸡市','material_id':'book'}
trusted,_,_=_values({'state':{}},values,curriculum)
result={'region_full_values':trusted['region'],'answer_sheets':[]}
for kind in ['shared_material','section']:
 paper=deepcopy(content())
 group={'node_id':'group','kind':kind,'parent_id':'s1','order':0,'number_label':None,'text':'阅读材料' if kind=='shared_material' else '分组小节','asset':None,'source_refs':[]}
 paper['nodes'].append(group)
 next(n for n in paper['nodes'] if n['node_id']=='q1')['parent_id']='group'
 validate_paper(paper)
 raw=answer_sheet_docx(paper,{'duration_minutes':60,'purpose':'formal'},None,{},None,confirmed=False)
 (out/f'answer-sheet-{kind}.docx').write_bytes(raw)
 doc=Document(BytesIO(raw));text='\n'.join(p.text for p in doc.paragraphs)
 result['answer_sheets'].append({'parent_kind':kind,'valid_paper':True,'question_present':'第1题' in text,'option_present':'A. 选项一' in text,'text':text})
(out/'extended.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
