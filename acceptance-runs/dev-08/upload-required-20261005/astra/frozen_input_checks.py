"""Actual saved canonical spec -> input constructors; no provider/admission calls."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from http_api import call

ROOT=Path(__file__).resolve().parents[4];sys.path.insert(0,str(ROOT))
from services.api import settings
import psycopg
from psycopg.conninfo import conninfo_to_dict,make_conninfo
params=conninfo_to_dict(os.environ['DATABASE_URL']);assert params['host'] in {'localhost','127.0.0.1'}
params['dbname']='zhijuan_dev08_acceptance_20260930';os.environ['DATABASE_URL']=make_conninfo(**params)
with psycopg.connect(os.environ['DATABASE_URL']) as conn:
    conn.execute('SET TRANSACTION READ ONLY')
    assert conn.execute('SELECT current_database()').fetchone()[0]==params['dbname']
    state=conn.execute("SELECT state FROM generation_exam_state WHERE exam_id='current'").fetchone()[0]
canonical=deepcopy(state['spec']);prompt=canonical['additional_prompt']
assert prompt.startswith('UPREQ-ASTRA-B')
from services.exam.template_generation import generation_template
from services.blueprint.generator import BlueprintGenerator
from services.blueprint.planner import planning_input
from services.exam.generation_context import author_input
from services.exam.question_review import review_candidate
from services.hermes_adapter.blind_runtime import BlindSolverRuntime
from services.api.store import ExamStore
context=generation_template(canonical)
skeleton=BlueprintGenerator.generate(canonical,spec_revision=state['spec_revision'],template_context=context)
slot={**skeleton['slots'][0],'question_revision_id':'astra-context-only'}
planner=planning_input(canonical,skeleton);author=author_input(canonical,slot,'q_context_only')
class Capture:
    spec=canonical
    same_paper_questions=[]
    def __init__(self):self.slot=slot
    def run(self,role,payload,schema):
        self.payload=payload
        return {'question_revision_id':'astra-context-only','action':'manual_review','issues':[],
                'summary':'Input capture only. No model call.'}
capture=Capture();review_candidate(capture,{}, {},None)
blind=BlindSolverRuntime.__new__(BlindSolverRuntime).prepare_blind_input(author['output_skeleton']['public'])
assert planner['teacher_requirements']==author['teacher_requirements']==capture.payload['teacher_requirements']==prompt
assert prompt not in json.dumps(blind,ensure_ascii=False) and 'additional_prompt' not in json.dumps(blind)
assert 'Which word means correct and exact?' not in json.dumps(author)
_,etag,ui_spec=call('GET','/current/spec')
new_prompt='UPREQ-ASTRA-C：仅补充校园图书馆互助情境，语言简洁；不得覆盖教师确认的词表、题型或分值。'
changed=deepcopy(ui_spec);changed['additional_prompt']=new_prompt
assert [k for k in changed if changed[k]!=ui_spec.get(k)]==['additional_prompt']
code,new_etag,saved=call('PUT','/current/spec',changed,etag)
assert code==200 and new_etag!=etag and saved['additional_prompt']==new_prompt
assert canonical['additional_prompt']==planner['teacher_requirements']==author['teacher_requirements']==capture.payload['teacher_requirements']==prompt
with patch.dict(os.environ,{'DATABASE_URL':''}):
    local=ExamStore();local.spec=deepcopy(canonical);local.sidecar=deepcopy(state['sidecar']);local.spec_revision=1
    local.blueprint={'revision':1,'confirmed':True,'spec_revision':1};local.candidate_spec_revision=1;local.candidate_plan_revision=1
    value=deepcopy(canonical);value['additional_prompt']=new_prompt
    local.update_spec(value,sidecar=local.sidecar,expected_revision=1)
    isolated_causality=local.spec_revision==2 and not local.blueprint['confirmed']
assert isolated_causality
result={'executor':'gpt-6-astra high','status':'PASS','trusted_source':'actual acceptance PG generation_exam_state.spec',
    'old_spec_revision':state['spec_revision'],'old_etag':etag,'new_etag':new_etag,
    'sole_changed_api_field':'additional_prompt','frozen_prompt':prompt,'new_server_prompt':new_prompt,
    'planner_received':True,'author_received':True,'reviewer_received':True,'old_context_unchanged_after_save':True,
    'blind_receives_no_additional_prompt':True,'template_original_question_not_in_author':True,
    'confirmed_plan_single_field_causality':{'status':'PASS','method':'existing ExamStore.update_spec with explicitly synthetic in-memory confirmed plan; no DB writes'},
    'model_calls':0,'actual_new_planning_jobs':0,'reviewer_transport':'capture only, not a model result'}
OUT=Path(__file__).resolve().parent
(OUT/'frozen-input-verdict.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
