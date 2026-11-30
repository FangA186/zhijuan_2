"""A rejected downstream specification must not relabel an already saved completion."""
from copy import deepcopy
from fastapi import HTTPException
from .repository import WorkbenchConflict
from .generation_workflow import GenerationWorkflowService


def advance_after_completion(repo, workbench, session, job, request):
    try:
        return GenerationWorkflowService.advance(workbench, session, job['message_id'],
            request['args'], request['teacher_text'], expected_spec_revision=job['base_spec_revision'])
    except (ValueError, HTTPException) as exc:
        if isinstance(exc, HTTPException) and exc.status_code >= 500:
            raise
        current = workbench.get(job['session_id'])
        if (not current or current['state'].get('structure') != session['state'].get('structure')
                or current['state'].get('task', {}).get('id') != job['job_id']):
            raise WorkbenchConflict('补齐已保存，但后续会话已变化；未覆盖新要求') from exc
        reason = ('考查范围展开后的知识点数量超过规格上限，请调整范围。'
                  if 'topics' in str(exc) and 'too long' in str(exc)
                  else '后续规格尚未通过校验，请核对已保存的要求。')
        workflow = deepcopy(current['state'].get('workflow') or {})
        workflow['draft'] = {**workflow.get('draft', {}), **deepcopy(request['args'].get('changes') or {})}
        workflow.pop('authorization', None)
        workflow.update(stage='specification', summary='题型与分值已补齐并保存。' + reason,
                        followup_error_code='SPECIFICATION_VALIDATION_FAILED')
        task = {'id':job['job_id'],'status':'COMPLETED','stage':'done'}
        workbench.save_workflow(job['session_id'], current['version'], workflow, task=task)
        from .command_worker import _replace
        _replace(repo, job['job_id'], completion_saved=True,
                 followup_stage='specification', followup_error_code='SPECIFICATION_VALIDATION_FAILED')
        return 'APPLIED', workflow['summary'], None, task, None, None
