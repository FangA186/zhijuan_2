"""Restore the partial-revision state before the failed slot-retry admission."""
import json
from pathlib import Path

from tools.local_runtime_config import load_dotenv
load_dotenv()
from services.api.repositories import PostgresJobRepository

HERE = Path(__file__).parent
sid = '4b2e0aa7-7229-5295-8274-9a63b08f084a'
backup = json.loads((HERE / 'backup' / 'pre-slot-retry-rows.json').read_text())
repo = PostgresJobRepository()
with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
    for lock in (sid, 'workbench:' + sid):
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
    row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE', (sid,)).fetchone()
    job = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE', (sid,)).fetchone()
    new_id = (row[1].get('workflow') or {}).get('source_choice_slot_retry', {}).get('new_job_id')
    assert row[0] >= 35 and job and job[0]['job_id'] == new_id, 'current state is not the slot-retry result'
    conn.execute('UPDATE workbench_sessions SET version=%s,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s',
                 (backup['session']['version'], json.dumps(backup['session']['snapshot']), sid))
    conn.execute('UPDATE generation_exam_state SET version=%s,state=%s::jsonb WHERE exam_id=%s',
                 (backup['exam_state']['version'], json.dumps(backup['exam_state']['state']), sid))
    conn.execute('DELETE FROM generation_job_outbox WHERE job_id=%s', (new_id,))
    conn.execute('DELETE FROM generation_job_results WHERE job_id=%s', (new_id,))
    conn.execute('DELETE FROM generation_job_result_revisions WHERE job_id=%s', (new_id,))
    conn.execute('DELETE FROM generation_jobs WHERE exam_id=%s', (sid,))
    conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)',
                 (sid, json.dumps(backup['job'])))
    conn.execute('DELETE FROM generation_job_history WHERE job_id=%s', (backup['job']['job_id'],))
print('restored partial job', backup['job']['job_id'])
