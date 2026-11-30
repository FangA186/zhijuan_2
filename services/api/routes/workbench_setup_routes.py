"""Preparation is saved independently of paid advice and question generation."""
from fastapi import APIRouter,Depends,Header,HTTPException
from pydantic import Field,StrictBool
from .exam_activity_routes import local_teacher
from .workbench_draft_routes import ModeRequest,_call,_key
from services.draft_first.repository import DraftRepository
from services.workbench.repository import WorkbenchRepository
from services.draft_first.input import prepare_draft_input
from services.draft_first.setup_state import generation_values

router=APIRouter(prefix='/v1/workbench/sessions',dependencies=[Depends(local_teacher)])

class RequirementsRequest(ModeRequest):
    text:str=Field(min_length=1,max_length=8000)
    referenced_file_ids:list[str]=Field(default_factory=list,max_length=10)

class SetupRequest(ModeRequest):
    values:dict

class AdviceRequest(ModeRequest):
    setup_id:str
    prompt:str=Field(min_length=1,max_length=3000)
    current_styles:dict|None=None
    authorize_model:StrictBool=False

class StyleChoiceRequest(ModeRequest):
    setup_id:str
    advice_job_id:str|None=None
    styles:dict|None=None
    unrestricted:StrictBool=False

class StartRequest(ModeRequest):
    setup_id:str
    authorize_model:StrictBool=False

@router.post('/{sid}/preparation/requirements')
def requirements(sid:str,body:RequirementsRequest,key:str|None=Header(None,alias='Idempotency-Key')):
    if not body.text.strip():raise HTTPException(422,'请填写命题要求')
    _call(lambda:DraftRepository().save_requirements(sid,body.target_version,_key(key),body.text,body.referenced_file_ids))
    from services.workbench.snapshot import snapshot
    return snapshot(sid)

@router.post('/{sid}/preparation/settings')
def settings(sid:str,body:SetupRequest,key:str|None=Header(None,alias='Idempotency-Key')):
    session=WorkbenchRepository().get(sid)
    if not session:raise HTTPException(404,'会话不存在')
    frozen=_call(lambda:prepare_draft_input(session,{**body.values,'question_styles':{'mode':'exclusive','items':[]}}))
    _call(lambda:DraftRepository().save_setup(sid,body.target_version,_key(key),frozen))
    return DraftRepository().paper(sid)

@router.post('/{sid}/preparation/style-advice',status_code=202)
def advise(sid:str,body:AdviceRequest,key:str|None=Header(None,alias='Idempotency-Key')):
    if not body.authorize_model:raise HTTPException(422,'获取风格建议需要明确允许AI调用')
    if not body.prompt.strip():raise HTTPException(422,'请填写风格偏好')
    repo=DraftRepository();key=_key(key)
    identity=[sid,body.target_version,body.setup_id,body.prompt]
    if body.current_styles is not None:
        from services.draft_first.question_styles import normalize_styles
        identity.append(_call(lambda:normalize_styles(body.current_styles)))
    with repo.psycopg.connect(repo.dsn) as conn:
        prior=_call(lambda:repo._prior(conn,sid,'draft-style-advice:'+sid+':'+key,repo.hash(identity)))
    if prior:return {'job_id':prior['job_id'],**repo.paper(sid)}
    from services.workbench.execution_runtime import require_background
    require_background(sid,'style-advice:'+key,'message')
    jid=_call(lambda:repo.admit_style_advice(sid,body.target_version,key,body.setup_id,body.prompt,body.current_styles))
    return {'job_id':jid,**DraftRepository().paper(sid)}

@router.post('/{sid}/preparation/style-choice')
def choose(sid:str,body:StyleChoiceRequest,key:str|None=Header(None,alias='Idempotency-Key')):
    _call(lambda:DraftRepository().choose_styles(sid,body.target_version,_key(key),body.setup_id,body.advice_job_id,body.styles,body.unrestricted))
    return DraftRepository().paper(sid)

@router.post('/{sid}/preparation/generate',status_code=202)
def generate(sid:str,body:StartRequest,key:str|None=Header(None,alias='Idempotency-Key')):
    if not body.authorize_model:raise HTTPException(422,'开始出题需要明确允许AI调用')
    repo=DraftRepository();key=_key(key)
    with repo.psycopg.connect(repo.dsn) as conn:
        prior=_call(lambda:repo._prior(conn,sid,'draft-generation:'+sid+':'+key,repo.hash([sid,body.target_version,{'setup_id':body.setup_id}])))
    if prior:return {'job_id':prior['job_id'],**repo.paper(sid)}
    from services.exam_batches import BatchManifestRepository
    if BatchManifestRepository().has_active_manifest(sid):
        raise HTTPException(409, '当前会话已保存多卷清单，多卷发起将在阶段二开放；如需单卷出题请先返回考试设置退回单卷')
    session=WorkbenchRepository().get(sid)
    if not session:raise HTTPException(404,'会话不存在')
    values=_call(lambda:generation_values(session,body.setup_id))
    frozen=_call(lambda:prepare_draft_input(session,values));frozen['setup_id']=body.setup_id
    from services.workbench.execution_runtime import require_background
    require_background(sid,'draft:'+key,'message')
    jid=_call(lambda:repo.admit_generation(sid,body.target_version,key,frozen,request_identity={'setup_id':body.setup_id}))
    return {'job_id':jid,**repo.paper(sid)}
