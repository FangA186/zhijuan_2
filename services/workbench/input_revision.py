"""Save input revisions and invalidate evidence without changing original files."""
import json
import hashlib
from datetime import datetime, timezone


def read_original(file):
    from services.template_search.service import TemplateService
    found = TemplateService.read_asset(file['template_id'], file['id'])
    if not found or file.get('status') != 'READY': raise ValueError('原始附件不可读取')
    if hashlib.sha256(found[1]).hexdigest() != found[0].get('sha256'):
        raise ValueError('原始附件内容与保存的SHA不一致，未重新提交')
    return file['name'], found[1]


def save_revision(conn, data, payload, key):
    state, sid = data['state'], data['session_id']
    row = conn.execute('SELECT message FROM workbench_messages WHERE session_id=%s AND message_id=%s',
        (sid, payload['message_id'])).fetchone()
    if not row or row[0].get('role') != 'user': raise ValueError('只能编辑当前会话的教师要求')
    files = payload['files']
    if len({f['id'] for f in files}) != len(files): raise ValueError('附件不能重复')
    registered = {}
    for item in files:
        row = conn.execute('SELECT file FROM workbench_files WHERE session_id=%s AND file_id=%s FOR SHARE',
            (sid, item['id'])).fetchone()
        if not row or row[0].get('kind') != 'original' or row[0].get('status') != 'READY':
            raise ValueError('只能选择当前会话已保存的原始附件')
        registered[item['id']] = row[0]
        if item['purpose'] == 'template' and item.get('material_text'):
            raise ValueError('参考模板原件文字需修改文件后重新上传；此处材料文本修订仅用于补充资料')
    from .upload_source_purposes import validate_purposed_files
    if files:
        sources = []
        for item in files:
            file = registered[item['id']]
            sources.append(read_original(file))
        validate_purposed_files(sources, [i for i, f in enumerate(files) if f['purpose'] == 'template'])
    if sum(len(f.get('material_text', '')) for f in files) > 20000: raise ValueError('材料修订总计不能超过20000字')
    count = sum(f['purpose'] == 'supplementary' for f in files)
    limit = min(8000, 20000 // max(count, 1))
    if any(len(f.get('material_text', '')) > limit for f in files):
        raise ValueError(f'当前附件数量下每份材料修订不能超过{limit}字，请精简后保存')
    revision = {**payload, 'id': key, 'status': 'DRAFT', 'saved_at': datetime.now(timezone.utc).isoformat()}
    state['input_revision'] = revision
    state.setdefault('message_text_revisions', {})[payload['message_id']] = payload['text']
    draft = (state.get('workflow') or {}).get('draft') or {}
    state['workflow'] = {'stage': 'specification', 'draft': draft,
        'summary': '要求与附件用途已保存；请确认后重新解析，尚未调用模型。'}
    for field in ('structure', 'native_template', 'reference_layout', 'upload_source_context'):
        state.pop(field, None)
    state['task'] = None
    conn.execute("UPDATE workbench_files SET file=jsonb_set(file,'{status}','\"STALE\"'::jsonb) "
        "WHERE session_id=%s AND kind IN ('blank','generated')", (sid,))
    row = conn.execute('SELECT version,state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE', (data['exam_id'],)).fetchone()
    if row:
        exam = dict(row[1]); exam['template_selection'] = None
        exam['blueprint'] = {**(exam.get('blueprint') or {}), 'confirmed': False}
        conn.execute('UPDATE generation_exam_state SET version=%s,state=%s::jsonb WHERE exam_id=%s',
            (row[0] + 1, json.dumps(exam), data['exam_id']))


def apply_revision(session_id, version, revision_id, key, *, repository=None):
    from .repository import WorkbenchRepository, WorkbenchConflict
    from services.template_documents.jobs import ParseJobRepository
    from .uploads import upload_structure
    repo = repository or WorkbenchRepository()
    prior = ParseJobRepository(repo.jobs).find_request_key(key)
    if prior:
        if prior.get('input_revision_id') != revision_id or prior.get('workbench_session_id') != session_id:
            raise WorkbenchConflict('请求标识已用于其他修订')
        return
    data = repo.get(session_id)
    revision = (data['state'] if data else {}).get('input_revision')
    if not data or data['version'] != version or not revision or revision['id'] != revision_id:
        raise WorkbenchConflict('修订或会话版本已变化，请重新读取')
    if revision.get('status') != 'DRAFT': raise WorkbenchConflict('本修订已经提交处理，不会重复调用')
    registrations = {f['id']: f for f in data['files'] if f.get('kind') == 'original'}
    files = []
    for item in revision['files']:
        ref = registrations.get(item['id'])
        if not ref: raise ValueError('修订附件不属于当前会话')
        files.append(read_original(ref))
    if not files: raise ValueError('请为重新解析选择参考模板文件；纯要求出卷见DEV-18')
    upload_structure(session_id, version, files, key, revision['text'],
        structure_upload_indexes=[i for i, f in enumerate(revision['files']) if f['purpose'] == 'template'],
        input_revision=revision)
