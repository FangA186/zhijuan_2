"""Exercise titles through the real repositories using connection-local temporary tables."""
import json
import os
import unittest
from contextlib import contextmanager
from types import SimpleNamespace

import psycopg
from psycopg import sql
from services.draft_first.repository import DraftRepository
from services.workbench.repository import WorkbenchConflict, WorkbenchRepository
from tools.local_runtime import load_dotenv


class SessionDisplayNames(unittest.TestCase):
    def setUp(self):
        load_dotenv()
        conn = psycopg.connect(os.environ['DATABASE_URL'])
        self.addCleanup(conn.close)
        for name in ('workbench_sessions', 'draft_first_sessions', 'workbench_commands',
                     'workbench_messages', 'workbench_files'):
            ident = sql.Identifier(name)
            conn.execute(sql.SQL('CREATE TEMP TABLE {} (LIKE public.{} INCLUDING ALL)').format(ident, ident))
        @contextmanager
        def connect(_dsn):
            yield conn
        jobs = SimpleNamespace(dsn='', psycopg=SimpleNamespace(connect=connect))
        self.repo = WorkbenchRepository(jobs)
        self.draft = DraftRepository(jobs)
        self.sid = self.repo.create('name-fixture', draft_first=True)
        self.conn = conn

    def test_existing_names_and_independent_alias(self):
        self.conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                          (json.dumps({'draft_setup': {'values': {'title': '旧试卷'}}}), self.sid))
        self.assertEqual(self.repo.list()[0]['title'], '旧试卷')
        self.repo.rename_session(self.sid, 1, '教研组')
        self.assertEqual(self.repo.get(self.sid)['title'], '教研组')
        self.assertEqual(self.repo.get(self.sid)['state']['draft_setup']['values']['title'], '旧试卷')
        self.assertTrue(self.repo.rename_session(self.sid, 1, '教研组'))
        with self.assertRaises(WorkbenchConflict):
            self.repo.rename_session(self.sid, 1, '过期修改')

    def test_saved_title_wins_even_when_settings_are_unchanged(self):
        frozen = {'values': {'title': '单元卷'}, 'source_state': {}, 'epoch': 'fixture'}
        self.draft.save_setup(self.sid, 1, 'first', frozen)
        session = self.repo.get(self.sid)
        setup = session['state']['draft_setup']['setup_id']
        self.repo.rename_session(self.sid, session['version'], '周五上课')
        self.draft.save_setup(self.sid, 1, 'first', frozen)
        self.assertEqual(self.repo.list()[0]['title'], '周五上课')
        self.draft.save_setup(self.sid, self.repo.get(self.sid)['version'], 'again', frozen)
        session = self.repo.get(self.sid)
        self.assertEqual(session['state']['draft_setup']['setup_id'], setup)
        self.assertEqual(session['title'], '单元卷')
        frozen['values']['title'] = '第二单元'
        self.draft.save_setup(self.sid, session['version'], 'next', frozen)
        self.assertEqual(self.repo.list()[0]['title'], '第二单元')
