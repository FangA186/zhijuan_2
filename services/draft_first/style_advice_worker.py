"""Bounded suggestion calls with explicit UNKNOWN preservation."""
from services.api.repositories import PostgresJobRepository
from .repository import DraftRepository
from .runtime import DraftRuntime,next_request
from .repository_base import now
from .artifact_fence import artifact_job_active
from .question_styles import normalize_styles


def run_style_advice(job_id,*,repository=None,runtime=None):
    jobs=repository or PostgresJobRepository();drafts=DraftRepository(jobs)
    job=jobs.get_by_job_id(job_id)
    if not job or job['status']!='QUEUED':return
    job=jobs.replace({**job,'status':'RUNNING','started_at':now()},job['version'])
    agent=runtime or DraftRuntime();previous=None;issue=None
    try:
        for _ in range(3):
            current=jobs.get_by_job_id(job_id)
            if not artifact_job_active(current):return
            request=next_request(current,'style_advisor',{**job['input'],'previous_candidate':previous,'validation_error':issue})
            job=jobs.replace({**current,'active_request':request,'attempts':[*current['attempts'],{'task_ref':request['task_ref'],'role':'style_advisor','status':'DISPATCHING'}]},current['version'])
            def emit(event):
                if event.get('event') in {'run_admitted','hermes_run_admitted'}:
                    active=jobs.get_by_job_id(job_id)
                    if artifact_job_active(active):jobs.replace({**active,'hermes_run_id':event.get('run_id') or event.get('session_id')},active['version'])
            result=agent.run(job,None,None,emit,lambda:not artifact_job_active(jobs.get_by_job_id(job_id)))
            current=jobs.get_by_job_id(job_id)
            if not artifact_job_active(current):return
            job=jobs.replace({**current,'usage':{**current.get('usage',{}),request['task_ref']:dict(result.usage)},
                'attempts':[*current['attempts'][:-1],{**current['attempts'][-1],'status':result.status}]},current['version'])
            if result.status in {'UNKNOWN','TIMED_OUT'}:
                drafts.finish_style_advice(job,'RECONCILING','建议结果待核对，未自动重发');return
            if result.status!='SUCCEEDED':
                drafts.finish_style_advice(job,'FAILED',result.error_code or '风格建议未成功');return
            previous=result.payload
            try:
                from .validation import schema_validate
                import json
                from pathlib import Path
                schema_validate(previous,json.loads((Path(__file__).resolve().parents[2]/'contracts/style-advice-v1.schema.json').read_text()))
                normalize_styles(previous['styles'])
            except (ValueError,KeyError,TypeError) as exc:issue=str(exc);continue
            drafts.finish_style_advice(job,'COMPLETED',suggestion=previous);return
        drafts.finish_style_advice(job,'FAILED','建议比例或结构校验失败，请调整描述后重试')
    except Exception:
        current=jobs.get_by_job_id(job_id)
        if artifact_job_active(current):
            unknown=(current.get('attempts') or [{}])[-1].get('status') in {'DISPATCHING','UNKNOWN','TIMED_OUT'}
            drafts.finish_style_advice(current,'RECONCILING' if unknown else 'FAILED',
                                      '运行中断，需核对原运行，不自动重发' if unknown else '本地校验未完成，请重新读取并检查设置')
