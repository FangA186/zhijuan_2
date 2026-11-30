"""Isolated schema fixtures; never dispatch a model or modify application rows."""
import json
import os
import unittest
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg import sql
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.control_repository import ControlRepository


class Database:
    def __init__(self, dsn, schema): self.dsn, self.schema = dsn, schema
    def connect(self, _dsn=None):
        conn = psycopg.connect(self.dsn)
        conn.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(self.schema)))
        return conn


class ControlFixture(unittest.TestCase):
    def setUp(self):
        dsn = os.environ['DATABASE_URL']
        self.schema = 'dev20_test_' + uuid4().hex
        with psycopg.connect(dsn) as conn: conn.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(self.schema)))
        self.db = Database(dsn, self.schema)
        self.jobs = object.__new__(PostgresJobRepository)
        self.jobs.psycopg, self.jobs.dsn = self.db, dsn
        self.repo = WorkbenchRepository(self.jobs)
        self.control = ControlRepository(self.repo)
        with self.db.connect() as conn:
            conn.execute(Path('database/009_workbench_sessions.sql').read_text().replace('BEGIN;', '').replace('COMMIT;', ''))
            conn.execute('CREATE TABLE generation_jobs(exam_id text primary key,snapshot jsonb)')
            conn.execute('CREATE TABLE generation_exam_state(exam_id text primary key,version int,state jsonb)')
        self.sid = self.repo.create('dev20-test-' + uuid4().hex)
        self.mid, self.jid = 'message-' + uuid4().hex, 'job-' + uuid4().hex
        self.seed()

    def seed(self, status='QUEUED', **extra):
        job = {'job_id': self.jid, 'exam_id': 'job:' + self.jid, 'job_kind': 'template_parse',
            'workbench_session_id': self.sid, 'status': status, 'version': 1, 'run_refs': {},
            'usage': {'source': 'unknown'}, **extra}
        state = {'task': {'id': self.jid, 'status': status, 'stage': 'queued'}, 'structure': {'version': 1},
            'workflow': {'stage': 'specification'}}
        message = {'id': self.mid, 'role': 'user', 'text': '原要求', 'attachments': []}
        with self.db.connect() as conn:
            conn.execute('INSERT INTO generation_jobs VALUES(%s,%s::jsonb) ON CONFLICT(exam_id) DO UPDATE SET snapshot=excluded.snapshot',
                (job['exam_id'], json.dumps(job)))
            conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s', (json.dumps(state), self.sid))
            conn.execute("INSERT INTO workbench_messages VALUES(%s,%s,1,'original',%s::jsonb,now()) ON CONFLICT DO NOTHING",
                (self.mid, self.sid, json.dumps(message)))
        return job

    def tearDown(self):
        with psycopg.connect(os.environ['DATABASE_URL']) as conn:
            conn.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(self.schema)))

    def payload(self, **changes):
        return {'message_id': self.mid, 'text': '新的命题要求', 'files': [], **changes}
