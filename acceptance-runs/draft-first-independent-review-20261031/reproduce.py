"""Read-only synthetic review probes; no database writes or model calls."""
from io import BytesIO
from pathlib import Path
import json
from docx import Document
from services.draft_first.input import _values
from services.draft_first.docx_helpers import node_bookmark
from services.draft_first.repository_read import DraftReadMixin
from services.draft_first.render_student import student_docx, answer_sheet_docx
from services.draft_first.validation import validate_paper
from tests.test_draft_render import content

result={}
try:
    _values({'state':{}},{'title':'验收卷','purpose':'formal','duration_minutes':90,'region':'陕西省宝鸡市'},None)
except ValueError as exc:
    result['region_form_rejected']=str(exc)
paper=content()
entry=next(x for x in DraftReadMixin._manifest(paper)['nodes'] if x['node_id']=='q1')
raw=student_docx(paper,{},None,{},None,confirmed=False)
doc=Document(BytesIO(raw))
actual=doc._element.xpath('//w:bookmarkStart/@w:name')
result['bookmark']={'manifest':entry['docx_bookmark'],'renderer':node_bookmark('q1'),'manifest_exists_in_docx':entry['docx_bookmark'] in actual}
# Two distinct leaf questions under one compound question.
paper['nodes']=[n for n in paper['nodes'] if n['node_id'] in ('s1','q1')]
for i in (1,2):
    paper['nodes'].append({'node_id':f'q1-{i}','kind':'subquestion','parent_id':'q1','order':i-1,'number_label':f'1({i})','text':f'小问{i}','asset':None,'source_refs':[]})
validate_paper(paper)
sheet=Document(BytesIO(answer_sheet_docx(paper,{},None,{},None,confirmed=True)))
text='\n'.join(p.text for p in sheet.paragraphs)
result['answer_sheet']={'text':text,'subquestion1_present':'1(1)' in text,'subquestion2_present':'1(2)' in text}
paper['nodes'].append({'node_id':'writing','kind':'paragraph','parent_id':'s1','order':1,'number_label':None,'text':'书写评价','asset':None,'source_refs':[]})
validate_paper(paper)
scoring={'items':[{'item_id':'writing-score','kind':'independent','owner_node_ids':['writing'],'points_x100':200,'status':'KNOWN'}]}
student=Document(BytesIO(student_docx(paper,{},scoring,{},None,confirmed=True)))
text='\n'.join(p.text for p in student.paragraphs)
result['independent_score_render']={'text':text,'two_points_visible':'2分' in text}
path=Path('acceptance-runs/draft-first-independent-review-20261031/reproduction.json');path.write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
