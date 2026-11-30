"""One explicitly authorized model call on a wholly synthetic paper."""
import json
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4
from tools.local_runtime import load_dotenv
load_dotenv()
from tests.draft_fixture import node
from services.draft_first.runtime import DraftRuntime,next_request
from services.draft_first.worker import _role_payload,_checked_payload
from services.draft_first.document import apply_proposal,restore_revision
from services.draft_first.render_student import student_docx
from services.draft_first.docx_helpers import pdf_from_docx

root=Path('.runtime/final-layout-edit-live-20261112')
root.mkdir(parents=True,exist_ok=True)
receipt=root/'result.json'
if receipt.exists():
    raise RuntimeError('A call was already recorded; reconcile instead of replaying')
document={'schema_version':1,'mode':'draft_first_v1','revision':1,'title':'排版功能合成测试卷',
          'status':'EDITABLE_DRAFT','completeness_issues':[],
          'nodes':[node('s','section',None,0,'计算题'),node('q1','question','s',0,'计算：2+3=____'),
                   node('q2','question','s',1,'计算：6+1=____'),node('old-note','paragraph','s',2,'请删除这条旧说明'),
                   node('keep-note','paragraph','s',3,'这条说明必须保留')]}
for index in [1,2]:
    document['nodes'][index]['number_label']=str(index)
spec={'title':document['title'],'duration_minutes':40,'layout_preferences':{'source':'standard_draft_v1'}}
request={'intent':'MODIFY','base_content_revision':1,'base_scoring_revision':0,
         'target_node_ids':[n['node_id'] for n in document['nodes']],
         'instruction':'将整卷字体设为12磅，行距1.2；将q1正文改成“计算：8+7=____”；删除old-note；在s末尾新增段落“请检查所有作答后再交卷”。保持q2和keep-note不变。'}
job={'job_id':'final-edit-live-'+str(uuid4()),'job_kind':'draft_paper_operation','attempts':[],
     'input':{'document':document,'request':request,'spec':spec,'sources':[],'scoring':None}}
role,payload=_role_payload(job)
job['active_request']=next_request(job,role,payload)
receipt.write_text(json.dumps({'task_ref':job['active_request']['task_ref'],'status':'DISPATCHING'}))
result=DraftRuntime().run(job,None,None,lambda _:None,lambda:False)
receipt.write_text(json.dumps(asdict(result),ensure_ascii=False,indent=2))
print('returned',result.status,dict(result.usage),result.error_code,flush=True)
assert result.status=='SUCCEEDED'
checked=_checked_payload(job,result.payload)
changed=apply_proposal(document,checked)['document']
by_id={n['node_id']:n for n in changed['nodes']}
assert 'old-note' not in by_id
assert by_id['q1']['text']=='计算：8+7=____'
assert by_id['q2']['text']=='计算：6+1=____'
assert by_id['keep-note']['text']=='这条说明必须保留'
assert any(n['text']=='请检查所有作答后再交卷' for n in changed['nodes'])
assert changed['format']['font_size_pt']==12 and changed['format']['line_spacing']==1.2
raw=student_docx(changed,spec,None,{},None,confirmed=False)
(root/'modified.docx').write_bytes(raw)
(root/'modified.pdf').write_bytes(pdf_from_docx(raw))
(root/'before.json').write_text(json.dumps(document,ensure_ascii=False))
(root/'after.json').write_text(json.dumps(changed,ensure_ascii=False))
restored=restore_revision([document,changed],1)
assert restored['nodes']==document['nodes']
assert restored['revision']==3
print('PASS real model proposal, scoped apply, add/change/delete/format, Word/PDF rendering, restore revision',flush=True)
