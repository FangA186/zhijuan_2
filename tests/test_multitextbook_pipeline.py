import copy
from types import SimpleNamespace
import pytest
from tests.test_curriculum_multiselect import repo
from tests.requirements_fixture import fixture
from services.curriculum.selection import resolve_selection
from services.requirements.input import prepare_input, session_epoch
from services.requirements.validation import validate_proposal
from services.requirements.planning_repair import check_coverage
from services.exam.student_generation_input import author_spec, author_slot
from services.workbench.generation_workflow import GenerationWorkflowService


def setup():
    repository=repo()
    original=repository.get_material_by_id
    def material(mid):
        row=original(mid)
        if row: row.grade_name='七年级';row.term_name='上册'
        return row
    repository.get_material_by_id=material
    selection=resolve_selection([{'material_id':'a','node_ids':['chapter1']},{'material_id':'b','node_ids':['chapter2']}],repository=repository)
    _,sources,structure,proposal=fixture()
    session={'state':{'structure':structure,'curriculum_selection':selection},'files':[],'messages':[]}
    values={'title':'合成卷','subject_label':'英语','grade_label':'七年级','textbook':'同名教材','module':'上册',
        'material_id':'a','curriculum_selection_hash':selection['selection_hash'],'region':'广东省深圳市',
        'purpose':'formal','duration_minutes':60,'total_score_x100':200,'taught_scope':{'topics':['按勾选范围']}}
    frozen=prepare_input(session,values,curriculum=SimpleNamespace(repo=repository),source_loader=lambda *_:copy.deepcopy(sources))
    return selection,session,values,frozen,proposal


def test_prepare_carries_both_books_and_namespaced_scope():
    selected,_,_,frozen,_=setup()
    assert frozen['curriculum_selection']==selected
    assert {n.get('material_id') for n in frozen['catalogue'].values()}=={'a','b'}
    assert any(s['id'].startswith('curriculum-selection:') for s in frozen['sources'])
    assert all(n['source_node_id']!='chapter2' for n in frozen['catalogue'].values() if n['material_id']=='a')


def test_model_cannot_drop_second_book_during_confirmation():
    selected,_,values,frozen,proposal=setup()
    proposal['scope']={'base':'selected_nodes','include_node_ids':selected['allowed_leaf_ids'],'exclude_node_ids':[]}
    proposal['requirements'][0]['evidence']=[{'source_id':s['id'],'quote':s['text'][:20]} for s in frozen['sources']]
    proposal['source_coverage']=[{'source_id':s['id'],'status':'interpreted','requirement_ids':['r1']} for s in frozen['sources']]
    result=validate_proposal(proposal,frozen['sources'],frozen['catalogue'],frozen['structure'],values['total_score_x100'])
    assert result['scope']['topics']==selected['allowed_leaf_ids']
    assert not result['questions']
    proposal['scope']['include_node_ids']=selected['allowed_leaf_ids'][:1]
    assert validate_proposal(proposal,frozen['sources'],frozen['catalogue'],frozen['structure'],200)['questions']


def test_planner_must_cover_each_selected_book_without_double_counting_fusion():
    selected,*_=setup()
    skeleton={'requirements_context':{'curriculum_selection':selected},'slots':[{'slot_id':'s1','teacher_requirement_bindings':[]}]}
    candidate={'slots':[{'slot_id':'s1','knowledge_ids':selected['allowed_leaf_ids'][:1],'requirement_ids':[]}]}
    with pytest.raises(ValueError,match='遗漏'):check_coverage(skeleton,candidate)
    candidate['slots'][0]['knowledge_ids']=selected['allowed_leaf_ids']
    check_coverage(skeleton,candidate)
    assert len(candidate['slots'])==1


def test_spec_build_and_student_author_inputs_keep_full_selection():
    selected,*_=setup()
    draft={'curriculum_selection':selected,'region':'测试地区','curriculum_system':'国标','grade_label':'七年级',
           'subject_label':'英语','stage_year':1,'duration_minutes':60,'sections':[],'taught_scope':{'topics':selected['allowed_leaf_ids']},
           'curriculum':{'textbook_id':'a','textbook_title':'同名教材','volume':'上册'}}
    confirmation={k:'fixture' for k in ('template_id','template_version','structure_version','confirmation_id','target_region')}
    spec=GenerationWorkflowService._build_spec(draft,confirmation)
    assert spec['curriculum_selection']==selected
    assert author_spec(spec)['curriculum_selection']==selected
    assert author_slot({'curriculum_selection':selected})['curriculum_selection']==selected


def test_editing_second_book_invalidates_session_identity():
    selected,session,*_=setup();before=session_epoch(session)
    session['state']['curriculum_selection']={**selected,'selection_hash':'changed'}
    assert session_epoch(session)!=before


def test_worker_sends_complete_selection_to_chunk_merge_and_reviewer():
    from unittest.mock import Mock,patch
    from tests.test_requirements_worker import Jobs
    from services.requirements.worker import run_interpretation
    from reference_code.adapter_contract import RunResult
    selection,_,_,frozen,proposal=setup()
    jobs=Jobs();jobs.job['input']=frozen;captured=[]
    runtime=Mock();sessions=Mock();sessions.current.return_value=True
    def respond(job,*args):
        request=job['active_request'];payload=request['payload'];captured.append((request['role'],payload['phase']))
        assert payload['curriculum_selection']==selection
        sources=payload['sources']
        if request['role']=='requirements_reviewer':
            return RunResult('SUCCEEDED',{'status':'PASS','summary':'合成复核','source_ids':[s['id'] for s in sources],'issues':[]},(),{},None)
        value=copy.deepcopy(proposal)
        value['scope']={'base':'selected_nodes','include_node_ids':selection['allowed_leaf_ids'],'exclude_node_ids':[]}
        value['requirements'][0]['evidence']=[{'source_id':s['id'],'quote':s['text'][:20]} for s in sources]
        value['source_coverage']=[{'source_id':s['id'],'status':'interpreted','requirement_ids':['r1']} for s in sources]
        return RunResult('SUCCEEDED',value,(),{},None)
    runtime.run.side_effect=respond
    with patch('services.requirements.worker.RequirementsRepository',return_value=sessions):
        run_interpretation('j',repository=jobs,runtime=runtime)
    assert jobs.job['status']=='COMPLETED'
    assert ('requirements_interpreter','extract_requirement_chunk') in captured
    assert ('requirements_interpreter','interpret_requirements') in captured
    assert ('requirements_reviewer','review_requirements') in captured
