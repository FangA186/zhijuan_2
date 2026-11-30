"""Session-scoped answer-card Word templates; upload is local and does not call AI."""
import hashlib
import json
from uuid import uuid4
from services.workbench.repository import WorkbenchConflict
from services.template_search.storage import TemplateFileStore, validate_files
from services.workbench.uploads import normalize_docx_packages

DOCX = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def save_answer_template(repo, sid, version, key, filename=None, raw=None):
    if not key or len(key) > 200:
        raise ValueError('上传标识无效，请重新选择文件')
    request_hash = hashlib.sha256(json.dumps([sid, version, filename, hashlib.sha256(raw).hexdigest() if raw else None]).encode()).hexdigest()
    store = TemplateFileStore()
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        repo._lock(conn, sid)
        command = 'answer-template:' + sid + ':' + key
        prior = repo._prior(conn, sid, command, request_hash)
        if prior:
            return
        row = repo._session(conn, sid, lock=True)
        if row[1] != version:
            raise WorkbenchConflict('会话已变化，请刷新后重新上传答题卡')
        repo._assert_idle(conn, row[2])
        state = dict(row[2])
        record = None
        if raw is not None:
            if not filename or not filename.lower().endswith(('.docx', '.doc', '.pdf', '.png', '.jpg', '.jpeg')):
                raise ValueError('请选择Word、PDF或PNG/JPG答题卡模板')
            prepared = validate_files([(filename, raw)])
            normalize_docx_packages(prepared)
            item = prepared[0]
            visual = None
            if item['media_type'] == DOCX:
                from .template_inventory import template_inventory
                template_inventory(item['bytes'])
            else:
                from .raster_reference import visual_pages
                visual = visual_pages(item['bytes'], item['media_type'], store, 'answer-template-' + sid)
            record = store.save('answer-template-' + sid, item['filename'], item['bytes'], item['media_type'], asset_id=str(uuid4()))
            record['visual'] = visual
            record['source_name'] = filename
        state['answer_sheet_template'] = record
        repo._save_state(conn, sid, state)
        repo._command(conn, command, sid, version, request_hash, {'saved': True})


def public_answer_template(record, sid):
    if not record:
        return None
    return {'id': record['asset_id'], 'name': record.get('source_name', record['filename']),
            'sha256': record['sha256'], 'status': 'READY', 'media_type': record['media_type'],
            'note': (record.get('visual') or {}).get('image_paper_assumption'),
            'download_url': f'/v1/workbench/sessions/{sid}/answer-sheet-template'}
