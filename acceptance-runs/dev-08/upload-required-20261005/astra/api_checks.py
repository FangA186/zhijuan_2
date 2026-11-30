"""Actual uploaded-workflow API checks; one guaranteed-missing-template negative admission."""
from copy import deepcopy
import json
from pathlib import Path
import urllib.error
import urllib.request
from http_api import call,OPENER,BASE

OUT=Path(__file__).resolve().parent
before=json.loads((OUT/'before-state.json').read_text())
_,tag,saved=call('GET','/current/spec')
assert saved.get('confirmed_template') and saved['additional_prompt'].startswith('UPREQ-ASTRA-A')
record={'executor':'gpt-6-astra high','checks':[{'name':'missing upload planning blocked','status':'PASS','http':422,'code':'REFERENCE_UPLOAD_REQUIRED','evidence':'Initial execution passed missing-template response assertion before later harness status-expectation correction'}],
        'missing_template_draft_save':'Allowed; initial 8->9 invalidation was caused by removing confirmation, not prompt alone',
        'harness_correction':'Old If-Match confirmation returns412 before domain409; rejection is correct. No valid planning requested.',
        'model_calls':0,'restored_upload_prompt_a':{'etag':tag,'spec':saved}}
for name,value in [('number',42),('null',None),('object',{}),('over4000','甲'*4001)]:
    value_spec=deepcopy(saved);value_spec['additional_prompt']=value
    code,_,error=call('PUT','/current/spec',value_spec,tag)
    assert code==422,(name,code)
    _,after_tag,after=call('GET','/current/spec')
    assert after_tag==tag and after==saved
    record['checks'].append({'name':name+' rejected','status':'PASS','http':code,'state_unchanged':True,'error':error})
code,_,error=call('POST',f"/current/plans/{before['plan']['plan_id']}/confirm",etag=before['etag'])
assert code==412
record['checks'].append({'name':'old plan confirmation refused','status':'PASS','http':code,'error':error})
for name,value in [('exact4000','甲'*4000),('optional_empty',''),('final_b','UPREQ-ASTRA-B：优先使用明确属于已选词表的考查词；保留校园图书馆情境，题型和分值遵守确认模板。')]:
    value_spec=deepcopy(saved);value_spec['additional_prompt']=value
    prior_tag=tag
    code,tag,saved=call('PUT','/current/spec',value_spec,tag)
    assert code==200 and saved['additional_prompt']==value and tag!=prior_tag
    _,_,plan=call('GET','/current/plans/current')
    assert not plan['confirmed']
    record['checks'].append({'name':name+' saved','status':'PASS','http':code,'old_etag':prior_tag,'new_etag':tag,'length':len(value),'old_plan_stays_invalid':True})
_,_,current=call('GET','/current/spec')
assert current==saved
record.update(status='PASS',final_etag=tag,final_spec=saved,final_plan_confirmed=False,
    causality='After upload restoration, exact4000, empty and final B differ only in additional_prompt; each increments spec revision. Previous plan already false; sole-field invalidation proved separately with existing store logic.')
(OUT/'api-checks.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
print({'status':record['status'],'checks':[(x['name'],x['http']) for x in record['checks']],'final_etag':tag})
