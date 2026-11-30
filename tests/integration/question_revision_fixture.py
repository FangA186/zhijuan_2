"""Synthetic fixtures confined to the explicitly supplied disposable PostgreSQL DB."""
import copy
import json
import os
from pathlib import Path
from uuid import uuid4

from psycopg.conninfo import conninfo_to_dict
from services.api.repositories import PostgresJobRepository
from services.exam.question_revisions import edit_revision_token
from tests.test_question_revisions import material_candidate, single_candidate


def repository():
    dsn = os.environ['ZHIJUAN_TEST_DATABASE_URL']
    info = conninfo_to_dict(dsn)
    assert info.get('dbname') == 'zhijuan_dev08_review_20261005'
    assert info.get('host') == '127.0.0.1'
    return PostgresJobRepository(dsn)


def install_schema(repo):
    root = Path(__file__).resolve().parents[2]
    with repo.psycopg.connect(repo.dsn) as conn:
        for name in ('003_generation_jobs.sql', '004_generation_exam_state.sql',
                     '007_versioned_question_edits.sql'):
            conn.execute((root / 'database' / name).read_text())


def fixture(repo, group=False):
    exam_id, job_id = 'edit-it-' + uuid4().hex, 'job-edit-' + uuid4().hex
    if group:
        candidate, slot = material_candidate()
    else:
        candidate = single_candidate()
        slot = {'slot_id': 'slot_q01', 'kind': 'single_choice', 'score_x100': 300, 'order': 1}
    slot.update(status='READY', question_revision_id=job_id + ':slot_q01')
    plan = {'confirmed': True, 'revision': 5, 'spec_revision': 4, 'plan_hash': 'synthetic-plan'}
    job = {'job_id': job_id, 'exam_id': exam_id, 'version': 1, 'spec_revision': 4,
           'revision': 5, 'status': 'COMPLETED', 'plan_snapshot': plan,
           'spec_snapshot': {'subject': '语文' if group else 'math'}, 'slots': [slot]}
    old_validation = {'overall_status': 'PASS', 'blind_evidence': {'old': True},
                      'reviewer_report': {'old': True}, 'revision': {'question_revision_id': 'old'}}
    affected = ['q01', 'q01.1', 'q01.2', 'slot_q01']
    draft = {'spec_revision': 4, 'blueprint': plan, 'spec': {},
             'validation': {key: copy.deepcopy(old_validation) for key in affected},
             'adjudications': {key: {'old': True} for key in [*affected, 'q99']}}
    with repo.psycopg.connect(repo.dsn) as conn:
        conn.execute('INSERT INTO generation_jobs VALUES (%s,%s::jsonb)', (exam_id, json.dumps(job)))
        conn.execute('INSERT INTO generation_exam_revisions VALUES (%s,4)', (exam_id,))
        conn.execute('INSERT INTO generation_exam_state VALUES (%s,1,%s::jsonb)', (exam_id, json.dumps(draft)))
        conn.execute('INSERT INTO generation_job_results(job_id,slot_id,candidate,validation) '
                     'VALUES (%s,%s,%s::jsonb,%s::jsonb)',
                     (job_id, slot['slot_id'], json.dumps(candidate), json.dumps(old_validation)))
    return exam_id, job_id, candidate, edit_revision_token(job_id, slot['slot_id'], 1, candidate)


def mutate_job(repo, exam_id, **fields):
    job = repo.get(exam_id)
    job.update(fields)
    return repo.replace(job, job['version'])
