"""Opt-in offline worker acceptance; PostgreSQL uses private empty tables and inference is loopback-only."""
import os
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch
from uuid import uuid4
from http.server import ThreadingHTTPServer

import psycopg
from psycopg import sql
from fastapi.testclient import TestClient

from services.api.main import app
from services.api.repositories import PostgresJobRepository
from services.presentations import artifact, engine
from services.worker.jobs import dispatch_outbox, run_job
from tests.presentation_provider_fixture import Stub, commands


@unittest.skipUnless(os.getenv('ZHIJUAN_PPT_MASTER_OFFLINE_TEST') == '1', 'requires installed PPT Master and local PostgreSQL')
class PresentationBackendFlow(unittest.TestCase):
    def setUp(self):
        base_dsn = os.environ['DATABASE_URL']
        schema = 'ppt_qa_' + uuid4().hex
        with psycopg.connect(base_dsn) as db:
            db.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
            for table in ('generation_jobs','generation_job_history','generation_job_outbox'):
                db.execute(sql.SQL('CREATE TABLE {}.{} (LIKE public.{} INCLUDING ALL)').format(
                    sql.Identifier(schema), sql.Identifier(table), sql.Identifier(table)))
        def cleanup():
            with psycopg.connect(base_dsn) as db:
                db.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))
        self.addCleanup(cleanup)
        provider = ThreadingHTTPServer(('127.0.0.1',0),Stub)
        self.addCleanup(provider.server_close)
        Thread(target=provider.serve_forever,daemon=True).start()
        self.addCleanup(provider.shutdown)
        commands.clear()
        dsn = psycopg.conninfo.make_conninfo(base_dsn, options='-c search_path=' + schema)
        self.enterContext(patch.dict(os.environ, {'DATABASE_URL':dsn,'ZHIJUAN_DSH_PROTOCOL':'anthropic-messages',
            'ZHIJUAN_DSH_BASE_URL':f'http://127.0.0.1:{provider.server_port}', 'ZHIJUAN_DSH_API_KEY':'synthetic-offline-key'}))
        self.enterContext(patch('services.public_errors.fastapi.explain',side_effect=AssertionError('unexpected explanation')))
        self.enterContext(patch.object(engine,'TIMEOUT_SECONDS',60))
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(artifact,'ROOT',Path(tmp)))
        from services.presentations import materials
        self.enterContext(patch.object(materials,'STORE',Path(tmp)/'upload-store'))

    def test_http_outbox_real_dsh_export_and_verified_download(self):
        client = TestClient(app)
        repo = PostgresJobRepository()
        url = '/v1/presentations/jobs'
        headers = {'Idempotency-Key':uuid4().hex}
        brief = {'topic':'科学课件','source_text':'月相变化','slide_count':2,'authorize_model':True}
        first = client.post(url, headers=headers, json=brief)
        self.assertEqual(first.status_code,202)
        job_id = first.json()['job_id']
        self.assertEqual(client.post(url,headers=headers,json=brief).json()['job_id'],job_id)
        self.assertEqual(client.post(url,headers=headers,json={**brief,'topic':'另一个主题'}).status_code,409)
        self.assertEqual(len(repo.pending_dispatches()),1)
        self.assertEqual(client.get(url+'/'+job_id+'/file').status_code,409)
        self.assertFalse(commands)
        dispatch_outbox(repository=repo,send=lambda task,args:run_job(args[0],repository=repo))
        self.assertEqual(repo.pending_dispatches(),[])
        final = client.get(url+'/'+job_id).json()
        self.assertEqual(final['status'],'COMPLETED',final)
        self.assertNotIn('brief',final)
        download = client.get(final['download_url'])
        self.assertEqual(download.status_code,200)
        self.assertEqual(download.headers['content-type'],artifact.MEDIA)
        artifact.validate(download.content,2)
        self.assertEqual(len(commands),2)
        run_job(job_id,repository=repo)
        self.assertEqual(len(commands),2)

    def test_uploaded_content_rules_and_original_template_reach_editable_output(self):
        from docx import Document
        from io import BytesIO
        from zipfile import ZipFile
        from lxml import etree as ET
        from tests.presentation_template_fixture import template_command
        self.enterContext(patch('tests.presentation_provider_fixture.sample_command',template_command))
        client=TestClient(app);repo=PostgresJobRepository()
        doc=Document();doc.add_paragraph('标题采用材料原文')
        buf=BytesIO();doc.save(buf)
        source=(Path(__file__).resolve().parents[2]/'acceptance-runs/ppt-master-backend-20261123/离线联调样稿.pptx').read_bytes()
        refs=[]
        for name,data,role in [('材料.txt','春季月相'.encode(),'reference'),('要求.docx',buf.getvalue(),'requirements'),
                               ('原版式.pptx',source,'template')]:
            res=client.post('/v1/presentations/materials',params={'filename':name},content=data,
                            headers={'Content-Type':'application/octet-stream'})
            self.assertEqual(res.status_code,201,res.text)
            refs.append({'id':res.json()['id'],'role':role})
        url='/v1/presentations/jobs'
        brief={'topic':'月相课件','slide_count':2,'materials':refs,'authorize_model':True}
        headers={'Idempotency-Key':uuid4().hex}
        job=client.post(url,json=brief,headers=headers)
        self.assertEqual(job.status_code,202,job.text)
        self.assertFalse(commands)
        self.assertEqual(client.post(url,json={**brief,'materials':refs[:1]},headers=headers).status_code,409)
        self.assertEqual(len(repo.pending_dispatches()),1)
        dispatch_outbox(repository=repo,send=lambda task,args:run_job(args[0],repository=repo))
        final=client.get(url+'/'+job.json()['job_id']).json()
        self.assertEqual(final['status'],'COMPLETED',final)
        with ZipFile(BytesIO(client.get(final['download_url']).content)) as output, ZipFile(BytesIO(source)) as old:
            self.assertIn('春季月相', ''.join(ET.fromstring(output.read('ppt/slides/slide1.xml')).itertext()))
            for part in ['ppt/slides/slide2.xml','ppt/slideMasters/slideMaster1.xml','ppt/theme/theme1.xml']:
                self.assertEqual(output.read(part),old.read(part))
