"""Actual atomic edit behavior; never substitute mock SQL for PostgreSQL evidence."""
import copy
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from services.exam.question_revisions import QuestionRevisionError, edit_revision_token
from tests.integration.question_revision_fixture import fixture, install_schema, mutate_job, repository


@unittest.skipUnless(os.getenv('ZHIJUAN_TEST_DATABASE_URL'), 'explicit disposable PostgreSQL DSN required')
class QuestionRevisionsPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = repository()
        install_schema(cls.repo)

    def test_save_refresh_revision_and_append_only_history(self):
        exam, job_id, candidate, token = fixture(self.repo, group=True)
        candidate['public']['prompt'][0]['text'] = '教师替换材料'
        saved = self.repo.revise_candidate(exam, 'q01', candidate, token)
        result = self.repo.current_results(exam)[0]
        self.assertEqual(saved['edit_revision'], result['edit_revision'])
        self.assertEqual(result['revision'], 2)
        self.assertNotEqual(token, result['edit_revision'])
        self.assertIsNone(result['validation']['blind_evidence'])
        self.assertNotIn('reviewer_report', result['validation'])
        self.assertEqual(result['validation']['revision']['question_revision_id'], f'{job_id}:slot_q01:edit:2')
        checks = {c['rule_id']: c for c in result['validation']['rule_checks']}
        self.assertEqual(checks['SHARED_MATERIAL_BINDING']['status'], 'PASS')
        self.assertEqual(checks['BLIND_COMPARISON']['status'], 'REVIEW')
        with self.repo.psycopg.connect(self.repo.dsn) as conn:
            draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s', (exam,)).fetchone()[0]
            self.assertEqual(set(draft['adjudications']), {'q99'})
            self.assertEqual(draft['validation'], {})
            old = conn.execute('SELECT validation FROM generation_job_result_revisions WHERE job_id=%s',
                               (job_id,)).fetchone()[0]
            self.assertEqual(old['blind_evidence'], {'old': True})
        with self.repo.psycopg.connect(self.repo.dsn) as conn, self.assertRaises(Exception):
            conn.execute('UPDATE generation_job_result_revisions SET origin=origin WHERE job_id=%s', (job_id,))
        with self.repo.psycopg.connect(self.repo.dsn) as conn, self.assertRaises(Exception):
            conn.execute('DELETE FROM generation_job_result_revisions WHERE job_id=%s', (job_id,))

    def test_two_writers_same_token_only_one_commits(self):
        exam, job_id, candidate, token = fixture(self.repo)
        def save(label):
            changed = copy.deepcopy(candidate)
            changed['public']['prompt'][0]['text'] += label
            try:
                self.repo.revise_candidate(exam, 'q01', changed, token)
                return 200
            except QuestionRevisionError as exc:
                return exc.status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(save, ('A', 'B')))
        self.assertEqual(sorted(statuses), [200, 412])
        with self.repo.psycopg.connect(self.repo.dsn) as conn:
            count = conn.execute('SELECT count(*) FROM generation_job_result_revisions WHERE job_id=%s',
                                 (job_id,)).fetchone()[0]
        self.assertEqual(count, 1)

    def test_active_published_wrong_score_and_kind_reject_without_history(self):
        for mode in ('RUNNING', 'PAUSED', 'RECONCILING', 'PUBLISHED', 'score', 'kind', 'stale'):
            exam, job_id, candidate, token = fixture(self.repo)
            if mode in ('RUNNING', 'PAUSED', 'RECONCILING'):
                mutate_job(self.repo, exam, status=mode)
            elif mode == 'PUBLISHED':
                with self.repo.psycopg.connect(self.repo.dsn) as conn:
                    conn.execute("UPDATE generation_exam_state SET state=jsonb_set(state,'{spec}',"
                                 "'{\"status\":\"PUBLISHED\"}'::jsonb) WHERE exam_id=%s", (exam,))
            elif mode == 'score':
                candidate['public']['score_x100'] = 200
            elif mode == 'kind':
                candidate['public']['kind'] = 'multiple_choice'
            else:
                token = 'a' * 64
            with self.subTest(mode=mode), self.assertRaises(QuestionRevisionError):
                self.repo.revise_candidate(exam, 'q01', candidate, token)
            self.assertEqual(self.repo.results(job_id)[0]['revision'], 1)
            with self.repo.psycopg.connect(self.repo.dsn) as conn:
                count = conn.execute('SELECT count(*) FROM generation_job_result_revisions WHERE job_id=%s',
                                     (job_id,)).fetchone()[0]
            self.assertEqual(count, 0)

    def test_current_read_does_not_reveal_stale_plan_or_spec(self):
        exam, job_id, candidate, _token = fixture(self.repo)
        result = self.repo.current_results(exam)[0]
        self.assertEqual(result['edit_revision'], edit_revision_token(job_id, 'slot_q01', 1, candidate))
        with self.repo.psycopg.connect(self.repo.dsn) as conn:
            conn.execute('UPDATE generation_exam_revisions SET spec_revision=6 WHERE exam_id=%s', (exam,))
        self.assertEqual(self.repo.current_results(exam), [])
        with self.repo.psycopg.connect(self.repo.dsn) as conn:
            conn.execute('UPDATE generation_exam_revisions SET spec_revision=4 WHERE exam_id=%s', (exam,))
            conn.execute("UPDATE generation_exam_state SET state=jsonb_set(state,'{blueprint,revision}','6'::jsonb) "
                         "WHERE exam_id=%s", (exam,))
        self.assertEqual(self.repo.current_results(exam), [])

    def test_consecutive_edits_archive_each_previous_revision(self):
        exam, job_id, candidate, token = fixture(self.repo)
        saved = self.repo.revise_candidate(exam, 'q01', candidate, token)
        saved['public']['prompt'][0]['text'] += '第二次'
        self.repo.revise_candidate(exam, 'q01', saved, saved['edit_revision'])
        self.assertEqual(self.repo.current_results(exam)[0]['revision'], 3)
        with self.repo.psycopg.connect(self.repo.dsn) as conn:
            archived = conn.execute('SELECT revision,origin FROM generation_job_result_revisions '
                                    'WHERE job_id=%s ORDER BY revision', (job_id,)).fetchall()
        self.assertEqual(archived, [(1, 'generated'), (2, 'teacher_edit')])

    def test_actual_http_save_requires_if_match_and_refresh_returns_new_token(self):
        from fastapi.testclient import TestClient
        from services.api.main import app
        from services.api.routes.exam_route_helpers import current_exam_only
        exam, _job_id, candidate, token = fixture(self.repo)
        # Mount the real app routes in a synthetic-exam harness; production current-only guard stays intact.
        override = patch.dict(app.dependency_overrides, {current_exam_only: lambda: None})
        override.start()
        self.addCleanup(override.stop)
        client = TestClient(app)
        url = f'/v1/exams/{exam}/questions/q01'
        self.assertEqual(client.put(url, json=candidate).status_code, 428)
        self.assertEqual(client.put(url, json=candidate, headers={'If-Match': 'invalid'}).status_code, 422)
        saved = client.put(url, json=candidate, headers={'If-Match': token})
        self.assertEqual(saved.status_code, 200)
        refreshed = TestClient(app).get(f'/v1/exams/{exam}/questions')
        self.assertEqual(refreshed.status_code, 200)
        self.assertEqual(refreshed.json()[0]['edit_revision'], saved.json()['edit_revision'])
        self.assertEqual(client.put(url, json=candidate, headers={'If-Match': token}).status_code, 412)
        self.assertEqual(client.post(f'/v1/exams/{exam}/adjudications', json={'item_id': 'q01'}).status_code, 501)
        self.assertEqual(client.get(f'/v1/exams/{exam}/adjudications').json(), {})
