"""Disposable schema/app, fixture sources and GET-only fake gateway; no worker/model."""
import io
import json
import os
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from services.api.settings import settings
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

HERE = Path(__file__).resolve().parent
META = HERE / 'test-environment.json'
original_dsn = os.environ['DATABASE_URL']
if not META.exists():
    meta = {'schema': 'dev20_browser_' + uuid4().hex, 'sessions': {}}
    with psycopg.connect(original_dsn) as conn:
        conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(meta['schema'])))
    META.write_text(json.dumps(meta, indent=2))
else: meta = json.loads(META.read_text())
os.environ['DATABASE_URL'] = make_conninfo(original_dsn, options='-csearch_path=' + meta['schema'])
os.environ['ZHIJUAN_SKIP_DOTENV'] = '1'
os.environ['ZHIJUAN_TEMPLATE_STORE_DIR'] = str(HERE / 'test-source-store')
for prefix in ['HERMES', 'HERMES_TEMPLATE_PARSER', 'HERMES_SOLVER']:
    os.environ[prefix + '_API_BASE_URL'] = 'http://127.0.0.1:8020'
    os.environ[prefix + '_API_KEY'] = 'local-fixture-only'
settings.template_store_dir = os.environ['ZHIJUAN_TEMPLATE_STORE_DIR']
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.template_search.storage import TemplateFileStore
from services.template_documents.jobs import ParseJobRepository
from services.workbench.upload_source_purposes import bind_source_purposes

jobs = PostgresJobRepository()
with jobs.psycopg.connect(jobs.dsn) as conn:
    for name in sorted((ROOT / 'database').glob('*.sql')):
        if name.name.startswith('001'): continue
        conn.execute(name.read_text().replace('BEGIN;', '').replace('COMMIT;', ''))

def seed(label, status):
    if label in meta['sessions']: return
    from docx import Document
    repo = WorkbenchRepository(jobs)
    sid = repo.create('dev20-browser-' + label + '-' + meta['schema'])
    tid, source_revision = str(uuid4()), str(uuid4())
    refs = []
    for name in ['新的参考模板.docx', '原参考模板.docx']:
        document = Document(); document.add_heading('材料编辑验收', 0)
        document.add_paragraph('一、选择题（10分）'); document.add_paragraph('1. 测试题（10分）。A.甲 B.乙')
        stream = io.BytesIO(); document.save(stream)
        refs.append({**TemplateFileStore().save(tid, name, stream.getvalue()), 'role': 'original'})
    refs = bind_source_purposes(refs, [1], source_revision)
    job = ParseJobRepository.new_job(tid, 'fixture-' + sid, 'fixture', 1, source_revision=source_revision,
        output_mode='structure_only', workbench_session_id=sid, workbench_target_version=1)
    job.update(status=status, workbench_message_id='upload:fixture-' + sid)
    if status == 'RUNNING': job.update(hermes_run_id='run_dev20_fixture', started_at=job['created_at'])
    message = {'id': job['workbench_message_id'], 'role': 'user', 'text': '原命题要求：10分，保留原件。',
        'created_at': job['created_at'], 'attachments': [{'asset_id': r['asset_id'], 'name': r['filename']} for r in refs]}
    state = {'task': {'id': job['job_id'], 'status': status, 'stage': 'queued'}, 'workflow': {'stage': 'specification'}}
    snapshot = {'template_id': tid, 'template_version': 1, 'structure_version': 1, 'source_kind': 'upload',
        'file_refs': refs, 'structure': {}, 'source_revision': source_revision, 'complete': False, 'confirmation_id': None}
    bundle = {'complete': True, 'errors': [], 'assets': [refs[1]], 'segments': [],
        'supplementary': {'schema_version': 1, 'groups': [{'complete': True, 'errors': [],
            'source_purpose': 'supplementary', 'asset_id': refs[0]['asset_id'], 'source_sha256': refs[0]['sha256'],
            'assets': [refs[0]], 'segments': [{'asset_id': refs[0]['asset_id'], 'kind': 'text', 'text': '原补充材料文字'}]}]}}
    with jobs.psycopg.connect(jobs.dsn) as conn:
        conn.execute("INSERT INTO exam_templates(template_id,current_version,source_kind) VALUES(%s,1,'upload')", (tid,))
        conn.execute('INSERT INTO exam_template_versions VALUES(%s,1,1,%s::jsonb,now())', (tid, json.dumps(snapshot)))
        conn.execute('INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) VALUES(%s,%s,%s::jsonb)',
            (tid, source_revision, json.dumps(bundle)))
        conn.execute('INSERT INTO generation_jobs VALUES(%s,%s::jsonb)', (job['exam_id'], json.dumps(job)))
        conn.execute("INSERT INTO workbench_messages VALUES(%s,%s,1,'fixture',%s::jsonb,now())", (message['id'], sid, json.dumps(message)))
        for ref in refs:
            file = {'id': ref['asset_id'], 'name': ref['filename'], 'template_id': tid, 'kind': 'original',
                'status': 'READY', 'version': None, 'source_purpose': ref['source_purpose'], 'media_type': ref['media_type']}
            conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,file) VALUES(%s,%s,'original',%s::jsonb)",
                (ref['asset_id'], sid, json.dumps(file)))
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=2 WHERE session_id=%s', (json.dumps(state), sid))
    meta['sessions'][label] = {'session_id': sid, 'job_id': job['job_id'], 'message_id': message['id'], 'files':
        [{'id': r['asset_id'], 'name': r['filename'], 'sha256': r['sha256']} for r in refs]}
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=2))

seed('queued', 'QUEUED'); seed('running', 'RUNNING')
from services.api.main import app

@app.get('/v1/runs/run_dev20_fixture')
def fixture_run():
    with (HERE / 'fake-gateway-get.log').open('a') as out: out.write('GET terminal fixture\n')
    return {'run_id': 'run_dev20_fixture', 'status': 'cancelled', 'completed': False, 'usage': {'total_tokens': 7}}

if __name__ == '__main__':
    print('Isolated DEV20 app ready; no worker, all model transports target fixture localhost')
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8020, access_log=False)
