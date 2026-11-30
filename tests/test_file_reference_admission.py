"""References are resolved under the same session transaction and bound to idempotency."""
import copy
import hashlib
import json
import unittest
from unittest.mock import Mock, patch
from services.workbench.repository import WorkbenchRepository
from services.workbench.file_references import bind_reference_digest
from services.workbench.file_reference_admission import prepare_upload_references, resolve_upload_references
from services.workbench.template_upload_link import lock_workbench_upload, link_workbench_upload
from tests.file_reference_fixtures import ReferenceConnection, reference


class FileReferenceAdmissionTests(unittest.TestCase):
    def test_message_references_and_private_free_metadata_are_persisted_atomically(self):
        conn = ReferenceConnection()
        jobs = Mock(dsn='fake', psycopg=Mock(connect=Mock(return_value=conn)))
        repo = WorkbenchRepository(jobs); repo.get = Mock(return_value={'version': 5})
        repo.admit_message('session-a', 4, 'key', '@范围.pdf 分析', 'teacher', referenced_file_ids=['asset-a'])
        message = json.loads(next(args[-1] for sql, args in conn.calls if sql.startswith('INSERT INTO workbench_messages')))
        job = json.loads(next(args[-1] for sql, args in conn.calls if sql.startswith('INSERT INTO generation_jobs')))
        self.assertEqual(message['file_references'], [reference()])
        self.assertEqual(job['file_references'], [reference()])
        self.assertNotIn('SELECTED_CONTENT', json.dumps(message) + json.dumps(job))
        self.assertIn('FOR UPDATE', next(sql for sql, _ in conn.calls if sql.startswith('SELECT version')))
        base = hashlib.sha256(json.dumps(['session-a', 4, '@范围.pdf 分析', 'teacher'], ensure_ascii=False).encode()).hexdigest()
        self.assertEqual(job['request_hash'], bind_reference_digest(base, ['asset-a']))

    def test_same_key_reference_replay_is_noop_but_changed_reference_set_conflicts(self):
        conn = ReferenceConnection()
        digest = hashlib.sha256(json.dumps(['session-a', 4, '分析', 'teacher'], ensure_ascii=False).encode()).hexdigest()
        conn.prior = (bind_reference_digest(digest, ['asset-a']),)
        jobs = Mock(dsn='fake', psycopg=Mock(connect=Mock(return_value=conn)))
        repo = WorkbenchRepository(jobs); repo.get = Mock(return_value={'version': 5})
        repo.admit_message('session-a', 4, 'key', '分析', 'teacher', referenced_file_ids=['asset-a'])
        self.assertFalse(any(sql.startswith('INSERT') for sql, _ in conn.calls))
        self.assertFalse(any('workbench_files' in sql for sql, _ in conn.calls))
        with self.assertRaises(ValueError):
            repo.admit_message('session-a', 4, 'key', '分析', 'teacher', referenced_file_ids=['different'])

    def test_invalid_cross_session_or_generated_reference_never_enqueues(self):
        for session, kind in (('other', 'original'), ('session-a', 'generated')):
            conn = ReferenceConnection(); conn.kind = kind
            jobs = Mock(dsn='fake', psycopg=Mock(connect=Mock(return_value=conn)))
            repo = WorkbenchRepository(jobs)
            with self.assertRaises(ValueError):
                repo.admit_message(session, 4, 'key', '分析', 'teacher', referenced_file_ids=['asset-a'])
            self.assertFalse(any('generation_job_outbox' in sql for sql, _ in conn.calls))

    def test_pending_index_maps_exact_snapshot_asset_and_safe_original_filename(self):
        conn = ReferenceConnection()
        snapshot = {'template_id': 'new-template', 'file_refs': [
            {'asset_id': 'new-0', 'filename': 'page1.png', 'media_type': 'image/png', 'sha256': 'c' * 64},
            {'asset_id': 'new-1', 'filename': 'page2_.png', 'media_type': 'image/png', 'sha256': 'd' * 64}]}
        labels = ['page1.png', 'page2？.png']
        job = {'job_id': 'job', 'workbench_session_id': 'session-a', 'source_revision': 'new-revision',
               'workbench_target_version': 4, 'referenced_file_ids': ['asset-a'],
               'referenced_upload_indexes': [1], 'reference_upload_labels': labels}
        job['pending_file_references'] = prepare_upload_references(job, snapshot, [1], labels)
        lock_workbench_upload(conn, job, snapshot=snapshot)
        self.assertEqual([r['asset_id'] for r in job['file_references']], ['asset-a', 'new-1'])
        pending = job['file_references'][1]
        self.assertEqual(pending['source_sha256'], 'd' * 64)
        self.assertEqual(pending['mention_name'], 'page2？.png')
        self.assertEqual(pending['content_status'], 'PENDING_PARSE')
        self.assertNotIn('truncated', pending)
        self.assertNotIn('pending_file_references', job)
        bad = copy.deepcopy(job)
        bad['pending_file_references'] = [pending]
        bad['reference_upload_labels'] = labels
        snapshot['file_refs'][1]['asset_id'] = 'different'
        with self.assertRaises(ValueError): resolve_upload_references(conn, bad, snapshot=snapshot)

    def test_uploaded_user_message_retains_original_attachments_and_separate_references(self):
        conn = ReferenceConnection()
        snapshot = {'template_id': 'new-template', 'file_refs': [
            {'asset_id': 'new', 'filename': 'new.pdf', 'media_type': 'application/pdf'}]}
        job = {'job_id': 'j', 'created_at': 'now', 'workbench_message_id': 'upload:k',
               'workbench_target_version': 4, 'request_hash': 'digest', 'workbench_text': '分析',
               'file_references': [reference()]}
        link_workbench_upload(conn, ('session-a', {}), snapshot, job)
        message = json.loads(next(args[-1] for sql, args in conn.calls if sql.startswith('INSERT INTO workbench_messages')))
        self.assertEqual(message['attachments'], [{'asset_id': 'new', 'name': 'new.pdf'}])
        self.assertEqual(message['file_references'], [reference()])


if __name__ == '__main__': unittest.main()
