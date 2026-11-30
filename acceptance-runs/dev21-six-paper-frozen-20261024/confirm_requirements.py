"""Explicit regression-only requirements, not inferred facts or publication approval."""
import json
from pathlib import Path
import httpx
from services.api.settings import settings
from services.curriculum import curriculum_service
from services.curriculum.scope_expander import _get_leaf_titles
OUT=Path(__file__).resolve().parent
cases=json.loads((OUT/'scoped-matrix.json').read_text())
configs={0:('98cb9cc4-4806-4ee5-882c-129f43285bf3','地理','七年级',75),
         1:('f83d3172-35fa-4912-8787-84893e64f58e','数学','九年级',120),
         4:('399e395b-ed98-44b2-903f-39f41f26a548','道德与法治','九年级',75),
         5:('d350d7ac-8166-4b30-88d4-1fe48457f8e8','道德与法治','七年级',75),
         2:('b7062df1-f929-458e-964c-d778f89ca255','语文','一年级',40)}
client=httpx.Client(base_url='http://127.0.0.1:8000',trust_env=False,timeout=60)
p=OUT/'requirement-trials.json';rows=json.loads(p.read_text()) if p.exists() else []
for i,(mid,subject,grade,duration) in configs.items():
    if i != int(__import__('sys').argv[1]):continue
    if any(r['case']==i for r in rows):continue
    row=cases[i];s=client.get('/v1/workbench/sessions/'+row['session_id']).json()
    assert s.get('structure') and s['task']['status'] in ['FAILED','COMPLETED']
    tree=curriculum_service.repo.get_chapter_tree(mid)
    topics=_get_leaf_titles(tree[:2] if i==0 else tree[:3] if i==2 else tree)
    if i==1:topics=json.loads((OUT.parent/'dev12-schema-stages-20261024/math-requirement-correction.json').read_text())['values']['taught_scope']['topics']
    values={'title':f'回归测试 {grade}{subject}学生卷','material_id':mid,'subject_label':subject,
        'grade_label':grade,'module':'上册','region':'云南省昆明市','purpose':'practice',
        'duration_minutes':duration,'taught_scope':{'topics':topics,'excluded_topics':[],'permitted_methods':[]}}
    record={'case':i,'session_id':row['session_id'],'values':values,'source_page_review':'contact-sheet page count and boundary review only',
            'status':'ADMISSION_STARTED'}
    rows.append(record);p.write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    r=client.post('/v1/workbench/sessions/'+row['session_id']+'/guidance',
        headers={'Idempotency-Key':f'dev21-scoped-guidance-{i}-v1'},json={'target_version':s['version'],
        'values':values,'confirm_and_continue':True,'acknowledge_source_completeness':True})
    record.update(http_status=r.status_code,status='ADMITTED' if r.is_success else 'REJECTED')
    if not r.is_success:record['detail']=r.json().get('detail')
    p.write_text(json.dumps(rows,ensure_ascii=False,indent=2));print(i,record['status'],record.get('detail'),flush=True)
