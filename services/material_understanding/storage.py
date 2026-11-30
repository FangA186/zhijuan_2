"""Persist original preparation materials without starting a parser or model."""
import json
from uuid import uuid4

from services.draft_first.repository_base import DraftRepositoryBase, now
from services.requirements.catalogue import digest
from services.template_search.storage import TemplateFileStore, MAX_TOTAL_BYTES, MAX_FILES
from services.workbench.repository import WorkbenchConflict


def pending():
    return {'id': None, 'status': 'PENDING', 'stale': True, 'values': {},
            'field_issues': [], 'source_status': [], 'error': None}


def save_upload(sid, version, files, key, text='', *, structure_upload_indexes=None,
                referenced_file_ids=None, referenced_upload_indexes=None, **unused):
    if not key or len(key) > 200:
        raise ValueError('Idempotency-Key 必填且最多200字符')
    if not files or len(files) > MAX_FILES or sum(len(raw) for _, raw in files) > MAX_TOTAL_BYTES:
        raise ValueError('附件数量或总大小超限')
    primary = list(range(len(files))) if structure_upload_indexes is None else structure_upload_indexes
    if len(set(primary)) != len(primary) or any(type(i) is not int or i < 0 or i >= len(files) for i in primary):
        raise ValueError('参考卷文件索引无效')
    repo = DraftRepositoryBase()
    identity = digest([version, [(name, digest(raw.hex())) for name, raw in files], text,
                       primary, referenced_file_ids or [], referenced_upload_indexes or []])
    command = 'material-upload:' + sid + ':' + key
    store, tid = TemplateFileStore(), str(uuid4())
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        repo._lock(conn, sid)
        prior = repo._prior(conn, sid, command, identity)
        if prior:
            return prior
        row = repo._session(conn, sid, lock=True)
        if row[1] != version:
            raise WorkbenchConflict('材料已变化，请刷新后重新提交')
        repo._assert_idle(conn, row[2])
        owned = {x[0] for x in conn.execute('SELECT file_id FROM workbench_files WHERE session_id=%s', (sid,))}
        if set(referenced_file_ids or []) - owned:
            raise ValueError('引用文件不属于当前会话')
        from services.draft_first.legacy_doc_source import convert_uploaded_template_doc
        refs, converted_refs = [], []
        for index, (name, raw) in enumerate(files):
            ref = {**store.save(tid, name, raw), 'role': 'original', 'upload_index': index,
                   'source_purpose': 'template' if index in primary else 'supplementary'}
            refs.append(ref)
            converted = convert_uploaded_template_doc(store, tid, ref, raw)
            if converted:
                converted_refs.append(converted)
        revision = str(uuid4())
        source = {'schema_version': 1, 'assets': [*refs, *converted_refs], 'pages': [], 'segments': [],
                  'complete': False, 'errors': [], 'file_parser': 'agent-original-v1'}
        snapshot = {'template_id': tid, 'template_version': 1, 'structure_version': 1,
                    'source_revision': revision, 'file_refs': refs, 'structure': {},
                    'complete': False, 'source_kind': 'upload', 'file_parser': 'agent-original-v1'}
        conn.execute("INSERT INTO exam_templates(template_id,current_version,source_kind) VALUES (%s,1,'upload')", (tid,))
        conn.execute('INSERT INTO exam_template_versions(template_id,template_version,structure_version,snapshot) VALUES (%s,1,1,%s::jsonb)', (tid, json.dumps(snapshot)))
        conn.execute('INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) VALUES (%s,%s,%s::jsonb)', (tid, revision, json.dumps(source)))
        from services.template_documents.service import TemplateDocumentService
        draft = TemplateDocumentService._empty_document(tid, refs)
        conn.execute('INSERT INTO exam_template_document_drafts(template_id,draft_version,document) VALUES (%s,1,%s::jsonb)', (tid, json.dumps(draft)))
        for ref in refs:
            item = {'id': ref['asset_id'], 'kind': 'original', 'name': ref['filename'],
                    'status': 'READY', 'version': None, 'template_id': tid,
                    'media_type': ref['media_type'], 'source_purpose': ref['source_purpose'],
                    'original_ref': ref}
            conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,file) VALUES (%s,%s,'original',%s::jsonb)", (item['id'], sid, json.dumps(item)))
        state = dict(row[2])
        state['material_understanding'] = pending()
        if primary:
            state['material_reference_id'] = tid
            state.pop('structure', None)
            state.pop('mineru_outline', None)
        state.pop('task', None)
        mid = 'material-upload:' + key
        message = {'id': mid, 'role': 'user', 'text': text, 'created_at': now(),
                   'attachments': [{'asset_id': r['asset_id'], 'name': r['filename']} for r in refs],
                   'execution': {'status': 'APPLIED', 'summary': '材料已保存，点击下一步由AI理解。', 'version': version + 1}}
        conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) VALUES (%s,%s,%s,%s,%s::jsonb)", (mid, sid, version, identity, json.dumps(message)))
        repo._save_state(conn, sid, state)
        result = {'template_id': tid, 'material_saved': True}
        repo._command(conn, command, sid, version, identity, result)
        return result


def save_supplement(sid, version, files, key, text='', material_texts=None):
    from services.workbench.snapshot import snapshot
    supplied = text + ''.join('\n附件说明（' + name + '）：' + value for name, value in (material_texts or {}).items())
    save_upload(sid, version, files, key, supplied, structure_upload_indexes=[])
    return snapshot(sid)
