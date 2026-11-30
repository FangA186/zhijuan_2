from copy import deepcopy
import pytest
from services.workbench.native_local_revalidation import revalidation_source
from services.workbench.plan_resume_guard import digest


def fixture():
    structure={'template_id':'t','version':1,'sections':[{'id':'s','questions':[
        {'id':'q1','number_label':'1','kind':None,'score_x100':None,'children':[]}]}],'material_groups':[]}
    candidate={'bindings':[],'component_roles':[],'asset_semantics':[]}
    old={'job_id':'old','status':'FAILED','native_bootstrap':True,'workbench_session_id':'session',
         'template_id':'t','source_revision':1,'original_sha256':'source','native_frozen_structure':structure,
         'native_binding_terminal':'SUCCEEDED','error_code':'HERMES_NATIVE_BINDING_REJECTED',
         'native_candidate':candidate,'native_candidate_sha256':digest(candidate),
         'native_rejection_diagnostic':'NATIVE_QUESTION_COVERAGE_INCOMPLETE',
         'hermes_run_id':'run_old','run_ids':['run_old'],'source_normalization':{'accepted':True},
         'usage_runs':[{'source':'budget_proxy','task_ref':'workbench-structure-old',
                        'prompt_tokens':2,'completion_tokens':3,'total_tokens':5}]}
    return old,deepcopy(old)


def test_score_completion_can_recompile_same_source_without_changing_saved_candidate():
    old,current=fixture();current['native_frozen_structure']['version']=2
    current['native_frozen_structure']['sections'][0]['questions'][0]['score_x100']=200
    candidate,_=revalidation_source(old,current)
    assert candidate==old['native_candidate'] and candidate is not old['native_candidate']


@pytest.mark.parametrize('change', ['unknown','foreign','changed_question','missing_usage','tampered_candidate'])
def test_revalidation_never_salvages_unknown_foreign_or_unsettled_candidates(change):
    old,current=fixture()
    if change=='unknown':old['status']='RECONCILING'
    if change=='foreign':current['workbench_session_id']='other'
    if change=='changed_question':current['native_frozen_structure']['sections'][0]['questions'][0]['id']='q2'
    if change=='missing_usage':old['usage_runs']=[]
    if change=='tampered_candidate':old['native_candidate']['bindings']=[{}]
    with pytest.raises(ValueError):revalidation_source(old,current)
