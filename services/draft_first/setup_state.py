"""Source-bound setup state shared by saving, advice and generation admission."""
from copy import deepcopy
from .difficulty import normalize_difficulty
from .paper_delivery import PAPER_ONLY, delivery_mode
from services.requirements.catalogue import digest
from services.requirements.input import session_epoch
from services.workbench.repository import WorkbenchConflict


def setup_epoch(session, values=None):
    state = session['state']
    if values is None:
        values = (state.get('draft_setup') or {}).get('values', {})
    card = {} if delivery_mode(values) == PAPER_ONLY else state.get('answer_sheet_template') or {}
    return digest([session_epoch(session), card.get('asset_id'), card.get('sha256')])


def database_epoch(conn, sid, state, values=None):
    files = [r[0] for r in conn.execute('SELECT file FROM workbench_files WHERE session_id=%s ORDER BY created_at,file_id', (sid,)).fetchall()]
    messages = [r[0] for r in conn.execute('SELECT message FROM workbench_messages WHERE session_id=%s ORDER BY created_at,message_id', (sid,)).fetchall()]
    return setup_epoch({'state': state, 'files': files, 'messages': messages}, values)


def require_setup(conn, sid, state, setup_id):
    setup = state.get('draft_setup')
    if not setup or setup.get('setup_id') != setup_id:
        raise WorkbenchConflict('考试设置版本已变化，请返回考试设置重新保存')
    if setup['source_epoch'] != database_epoch(conn, sid, state):
        raise WorkbenchConflict('教材、要求或附件已变化，请重新保存考试设置')
    from services.requirements.source_state import assert_source_state
    assert_source_state(conn, {'source_state': setup.get('source_state', {})})
    return setup


def setup_projection(conn, sid, state):
    setup = deepcopy(state.get('draft_setup'))
    if not setup:
        return None
    setup['values'] = normalize_difficulty(setup.get('values', {}))
    region = setup['values'].get('region')
    if isinstance(region, dict):
        from services.regions.catalog import get_region
        try:
            trusted = get_region(region.get('province_code'), region.get('city_code'))
            setup['region_label'] = trusted['province_name'] + trusted['city_name']
        except ValueError:
            pass
    advice=setup.get('advice') or {}
    if advice.get('job_id'):
        row=conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s",(advice['job_id'],)).fetchone()
        if row:advice.update(status=row[0]['status'],error=row[0].get('error') or advice.get('error'))
    setup['stale'] = setup['source_epoch'] != database_epoch(conn, sid, state)
    from services.requirements.source_state import assert_source_state
    try:assert_source_state(conn,{'source_state':setup.get('source_state',{})})
    except WorkbenchConflict:setup['stale']=True
    setup.pop('source_epoch', None); setup.pop('source_state', None)
    return setup


def generation_values(session, setup_id):
    setup = session['state'].get('draft_setup')
    if not setup or setup['setup_id'] != setup_id or setup['source_epoch'] != setup_epoch(session):
        raise WorkbenchConflict('考试设置或材料已变化，请返回确认后再开始出题')
    advice = setup.get('advice') or {}
    if advice.get('status') in {'QUEUED','RUNNING','RECONCILING'}:
        raise WorkbenchConflict('风格建议仍在处理或待核对，不能开始新的出题任务')
    if setup.get('style_decision') not in {'adopted','unrestricted'}:
        raise ValueError('请采用风格建议，或明确选择不限风格')
    return {**deepcopy(setup['values']), 'question_styles': deepcopy(setup.get('accepted_styles') or {'mode':'exclusive','items':[]})}


def style_task(job):
    status=job.get('status')
    message={'QUEUED':'风格建议已排队','RUNNING':'正在拟定风格建议','COMPLETED':'风格建议已准备好，等待采用',
             'FAILED':'风格建议未完成，可修改描述后重试','RECONCILING':'风格建议结果待核对，不自动重发','CANCELLED':'风格建议已取消'}.get(status,'正在读取风格建议状态')
    return {'id':job['job_id'],'kind':'draft_style_advice','stage':'style_advice','status':status,
            'version':job.get('version'),'updated_at':job.get('updated_at'),'error':job.get('error'),
            'feedback':{'message':message}}
