"""Regression test: saving unchanged requirements must not invalidate material understanding."""
from contextlib import nullcontext
from unittest import TestCase
from unittest.mock import MagicMock

from services.draft_first.repository_setup import DraftSetupMixin


class _FakeRepo(DraftSetupMixin):
    def __init__(self, prev_msg):
        self.dsn = 'fake'
        self.saved_state = False
        self.recorded_cmd = None
        self.inserted_msg = False
        conn = MagicMock()
        conn.transaction.return_value = nullcontext()

        def execute(sql, params=None):
            res = MagicMock()
            if 'FROM workbench_files' in sql:
                res.fetchall.return_value = []
            elif 'FROM workbench_messages' in sql:
                res.fetchone.return_value = (prev_msg,)
            elif 'INSERT INTO workbench_messages' in sql:
                self.inserted_msg = True
            return res

        conn.execute.side_effect = execute
        self.psycopg = MagicMock()
        self.psycopg.connect.return_value = nullcontext(conn)

    def hash(self, value): return 'h'
    def _lock(self, conn, sid): pass
    def _prior(self, conn, sid, cmd, fp): return None
    def _session(self, conn, sid, lock=False):
        return (sid, 3, {'requirements_message_id': 'draft-requirements:old'})
    def _assert_idle(self, conn, state): pass
    def _draft(self, conn, sid): pass
    def _save_state(self, conn, sid, state): self.saved_state = True
    def _command(self, conn, cmd, sid, version, fp, result): self.recorded_cmd = result


class SaveRequirementsUnchangedTests(TestCase):
    def test_unchanged_text_and_refs_is_noop_and_preserves_state(self):
        repo = _FakeRepo({'id': 'draft-requirements:old', 'text': '只要第一题和第二题', 'attachments': []})
        repo.save_requirements('s1', 3, 'k1', '  只要第一题和第二题  ', [])
        self.assertFalse(repo.inserted_msg)
        self.assertFalse(repo.saved_state)
        self.assertEqual(repo.recorded_cmd, {'saved': True, 'unchanged': True})

    def test_changed_text_inserts_message_and_updates_state(self):
        repo = _FakeRepo({'id': 'draft-requirements:old', 'text': '只要第一题和第二题', 'attachments': []})
        repo.save_requirements('s1', 3, 'k2', '改成三道题', [])
        self.assertTrue(repo.inserted_msg)
        self.assertTrue(repo.saved_state)
        self.assertEqual(repo.recorded_cmd, {'saved': True})
