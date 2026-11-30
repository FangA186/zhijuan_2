"""Keep an interrupted run auditable while returning its original session to editing."""
from datetime import datetime, timezone

from services.workbench.repository import WorkbenchConflict
from .storage import pending


def can_return_to_materials(state, active):
    if len(active) != 1:
        return False
    job = active[0]
    jid = job.get('job_id')
    if not (jid and job.get('job_kind') == 'material_understanding'
            and job.get('status') == 'RECONCILING' and job.get('control_interrupt')
            and job.get('stop_requested') and (state.get('task') or {}).get('id') == jid
            and (state.get('material_understanding') or {}).get('id') == jid
            and jid in (state.get('interruption') or {}).get('job_ids', [])):
        return False
    try:
        deadline = datetime.fromisoformat(job['deadline_utc'])
        return deadline <= datetime.now(timezone.utc)
    except (KeyError, TypeError, ValueError):
        return False


def return_to_materials(state, policy):
    if not policy['can_return_to_materials']:
        raise WorkbenchConflict('当前任务不能返回材料编辑，请重新读取。')
    # The versioned control command stores the previous snapshot. The old job
    # remains fenced and reconciling, including all run references and usage.
    state.pop('task')
    state.pop('interruption')
    state['material_understanding'] = pending()
    state['workflow'] = {**state.get('workflow', {}), 'stage': 'specification', 'summary': ''}
