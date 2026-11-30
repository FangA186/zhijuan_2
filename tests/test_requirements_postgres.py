"""Explicit isolated PostgreSQL acceptance; never defaults to the user's draft database."""
import copy
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from unittest.mock import Mock, patch
from reference_code.adapter_contract import RunResult
from services.api.repositories import PostgresJobRepository
from services.requirements.repository import RequirementsRepository
from services.workbench.repository import WorkbenchConflict
from services.requirements.input import session_epoch
from services.requirements.catalogue import digest
from services.requirements.confirmation import confirm
from services.requirements.worker import run_interpretation
from tests.requirements_fixture import fixture


@unittest.skipUnless(os.getenv('TEST_REQUIREMENTS_DSN'), 'explicit isolated PostgreSQL required')
class RequirementsPostgresTests(unittest.TestCase):
    def setUp(self):
        self.jobs=PostgresJobRepository(os.environ['TEST_REQUIREMENTS_DSN']); self.repo=RequirementsRepository(self.jobs)
        self.sid='fixture-'+uuid4().hex
        nodes,sources,structure,self.proposal=fixture()
        with self.jobs.psycopg.connect(self.jobs.dsn) as db:
            db.execute('INSERT INTO workbench_sessions(session_id,exam_id,title,snapshot) VALUES (%s,%s,%s,%s::jsonb)',
                       (self.sid,self.sid,'合成测试',json.dumps({'structure':structure})))
        session=self.repo.session(self.sid)
        self.frozen={'values':{'total_score_x100':200},'sources':sources,'catalogue':nodes,
                     'catalogue_hash':digest(nodes),'structure':structure,'epoch':session_epoch(session),
                     'material':{'id':'synthetic','title':'合成教材'}}
        self.frozen['input_hash']=digest(self.frozen)

    def respond(self, job, *args):
        if job['active_request']['role'] == 'requirements_reviewer':
            return RunResult('SUCCEEDED', {'status':'PASS','summary':'合成复核','source_ids':['scope:0'],'issues':[]}, (), {}, None)
        return RunResult('SUCCEEDED', self.proposal, (), {}, None)

    def test_concurrent_duplicate_admission_and_confirmation_are_idempotent(self):
        def admit(_): return self.repo.admit(self.sid,1,'same',self.frozen,None)
        with ThreadPoolExecutor(max_workers=2) as pool: ids=list(pool.map(admit,range(2)))
        self.assertEqual(ids[0],ids[1]); jid=ids[0]
        with self.jobs.psycopg.connect(self.jobs.dsn) as db:
            count=db.execute('SELECT count(*) FROM generation_job_outbox WHERE job_id=%s',(jid,)).fetchone()[0]
        self.assertEqual(count,1)
        runtime=Mock();runtime.run.side_effect=self.respond
        run_interpretation(jid,repository=self.jobs,runtime=runtime)
        session=self.repo.session(self.sid)
        self.assertNotIn('requirements_confirmation',session['state'])
        with patch('services.requirements.confirmation.prepare_input',return_value=self.frozen):
            confirmed=confirm(self.sid,session['version'],jid,digest(self.proposal),self.frozen['values'],'confirm',repository=self.repo)
            again=confirm(self.sid,session['version'],jid,digest(self.proposal),self.frozen['values'],'confirm',repository=self.repo)
        self.assertEqual(confirmed['version'],again['version'])
        self.assertEqual(confirmed['state']['requirements_confirmation']['scope']['excluded_topics'],['课文4'])
        self.assertNotIn('plan_id',confirmed['state']['workflow'])

    def test_stale_material_rejects_confirmation(self):
        jid=self.repo.admit(self.sid,1,'start',self.frozen,None)
        runtime=Mock();runtime.run.side_effect=self.respond
        run_interpretation(jid,repository=self.jobs,runtime=runtime)
        session=self.repo.session(self.sid);changed={**self.frozen,'input_hash':'changed'}
        with patch('services.requirements.confirmation.prepare_input',return_value=changed):
            with self.assertRaises(WorkbenchConflict):
                confirm(self.sid,session['version'],jid,digest(self.proposal),self.frozen['values'],'confirm',repository=self.repo)

    def test_worker_redelivery_does_not_call_twice(self):
        jid=self.repo.admit(self.sid,1,'once',self.frozen,None)
        runtime=Mock();runtime.run.return_value=RunResult('UNKNOWN',None,(),{},'unknown')
        run_interpretation(jid,repository=self.jobs,runtime=runtime)
        run_interpretation(jid,repository=self.jobs,runtime=runtime)
        self.assertEqual(runtime.run.call_count,1)
        self.assertEqual(self.jobs.get_by_job_id(jid)['status'],'RECONCILING')

    def test_source_revision_change_blocks_confirmation_under_lock(self):
        identity = 'source-' + uuid4().hex
        with self.jobs.psycopg.connect(self.jobs.dsn) as db:
            db.execute('INSERT INTO exam_templates(template_id,current_version,source_kind) VALUES (%s,1,%s)', (identity, 'upload'))
            db.execute('INSERT INTO exam_template_document_sources(template_id,source_revision,source_bundle) VALUES (%s,%s,%s::jsonb)',
                       (identity, 'old', json.dumps({'complete': True})))
        self.frozen['source_state'] = {identity: {'revision': 'old', 'bundle_hash': digest({'complete': True})}}
        self.frozen['input_hash'] = digest({k: v for k, v in self.frozen.items() if k != 'input_hash'})
        jid = self.repo.admit(self.sid, 1, 'start', self.frozen, None)
        runtime = Mock(); runtime.run.side_effect = self.respond
        run_interpretation(jid, repository=self.jobs, runtime=runtime)
        session = self.repo.session(self.sid)
        with self.jobs.psycopg.connect(self.jobs.dsn) as db:
            db.execute('UPDATE exam_template_document_sources SET source_revision=%s WHERE template_id=%s', ('new', identity))
        with patch('services.requirements.confirmation.prepare_input', return_value=self.frozen):
            with self.assertRaises(WorkbenchConflict):
                confirm(self.sid, session['version'], jid, digest(self.proposal), self.frozen['values'], 'confirm', repository=self.repo)
