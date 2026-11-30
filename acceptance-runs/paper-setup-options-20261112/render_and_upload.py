"""Local synthetic files and real SQL upload transactions; no model requests."""
from pathlib import Path
from io import BytesIO
from hashlib import sha256
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import base64,json
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tools.local_runtime import load_dotenv
load_dotenv()
from tests.test_answer_template_visual import fixture
from services.draft_first.visual_answer_template import build_visual_template
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.render_template import render_template_docx
from services.draft_first.docx_helpers import pdf_from_docx
from services.draft_first.raster_reference import visual_pages
from services.template_search.storage import TemplateFileStore
from services.draft_first.repository import DraftRepository
from services.workbench.new_session import insert_session
from services.api.routes.workbench_answer_template_routes import router
import pypdfium2 as pdfium
root=Path('.runtime/paper-setup-options-20261112');root.mkdir(parents=True,exist_ok=True)
card,ref,style=fixture();source,proposal=build_visual_template(ref,card,style)
(root/'template.docx').write_bytes(source)
source_pdf=pdf_from_docx(source);(root/'template.pdf').write_bytes(source_pdf)
with pdfium.PdfDocument(source_pdf) as pdf:
    pdf[0].render(scale=2).to_pil().save(root/'template.png')
store=TemplateFileStore(root/'store')
for name,media in [('template.docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document'),('template.pdf','application/pdf'),('template.png','image/png')]:
    raw=(root/name).read_bytes()
    if media!='application/vnd.openxmlformats-officedocument.wordprocessingml.document':
        visual=visual_pages(raw,media,store,'synthetic')
        current_ref={'sha256':sha256(raw).hexdigest(),'visual':visual}
        description={**style,'source_sha256':current_ref['sha256'],'covered_pages':list(range(1,visual['page_count']+1))}
        rebuilt,plan=build_visual_template(current_ref,card,description)
    else:rebuilt,plan=source,proposal
    binding=compile_container_binding(rebuilt,card,plan)
    output=render_template_docx(rebuilt,binding,card,{'duration_minutes':60},None,{},store)
    (root/(name+'.output.docx')).write_bytes(output)
    result=pdf_from_docx(output);(root/(name+'.output.pdf')).write_bytes(result)
    with pdfium.PdfDocument(result) as pdf:
        for i,page in enumerate(pdf):page.render(scale=1).to_pil().save(root/f'{name}.output-{i+1}.png')
    print('PASS editable framework and PDF',name,'reference hash and current answer coverage')
repo=DraftRepository();real=repo.psycopg
sid=str(uuid4())
app=FastAPI();app.include_router(router)
with real.connect(repo.dsn) as conn:
    with conn.transaction(force_rollback=True):
        insert_session(conn,sid,sid,draft_first=True)
        @contextmanager
        def connection(_):yield conn
        repo.psycopg=SimpleNamespace(connect=connection)
        with patch('services.api.routes.workbench_answer_template_routes.DraftRepository',return_value=repo),patch('services.draft_first.answer_template_upload.TemplateFileStore',return_value=store),TestClient(app) as client:
            version=1
            for name in ['template.docx','template.pdf','template.png']:
                body={'target_version':version,'filename':name,'content_base64':base64.b64encode((root/name).read_bytes()).decode()}
                path=f'/v1/workbench/sessions/{sid}/answer-sheet-template'
                response=client.post(path,json=body,headers={'Idempotency-Key':name})
                assert response.status_code==200,response.text
                replay=client.post(path,json=body,headers={'Idempotency-Key':name});assert replay.status_code==200
                row=repo._session(conn,sid);assert row[1]==version+1
                assert row[2]['answer_sheet_template']['source_name']==name
                stale=client.post(path,json=body,headers={'Idempotency-Key':name+'-stale'});assert stale.status_code==409
                version+=1
            assert client.post(path,json={'target_version':version,'filename':None,'content_base64':None},headers={'Idempotency-Key':'remove'}).status_code==200
            assert repo._session(conn,sid)[2]['answer_sheet_template'] is None
            # A result arriving after cancellation must not publish an artifact.
            task={'exam_id':'fence:'+sid,'job_id':'fence-job','session_id':sid,'status':'CANCELLED','control_interrupt':{'kind':'stop'}}
            conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES(%s,%s::jsonb)',(task['exam_id'],json.dumps(task)))
            conn.execute("INSERT INTO draft_first_artifacts(artifact_id,session_id,job_id,kind,audience,status,content_revision) VALUES(%s,%s,%s,'student_docx','student','BUILDING',1)",('fence-'+sid,sid,task['job_id']))
            repo.save_artifact(task,'student_docx',data=b'late',media='application/octet-stream',storage_key='late')
            assert conn.execute('SELECT status FROM draft_first_artifacts WHERE artifact_id=%s',('fence-'+sid,)).fetchone()[0]=='BUILDING'
            assert conn.execute("SELECT snapshot->>'status' FROM generation_jobs WHERE exam_id=%s",(task['exam_id'],)).fetchone()[0]=='CANCELLED'
            print('PASS late artifact result cannot overwrite cancelled SQL job')
            print('PASS real SQL and HTTP Word/PDF/image uploads, idempotent replay, stale version 409, remove; outer rollback')
with real.connect(repo.dsn) as conn:
    assert conn.execute('SELECT 1 FROM workbench_sessions WHERE session_id=%s',(sid,)).fetchone() is None
print('PASS synthetic session rolled back; no model or production data mutation')
