"""One scoped recovery: no author request existed before source-text preflight failed."""
import copy,json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.generation_retry_repository import assert_retry_frozen
from services.api.job_attempts import prepare_resume
from services.exam.template_generation import reference_text_for_originality
r=Path(__file__).parent;repo=PostgresJobRepository();jid='366c2bec-f7cc-4d89-92f7-93bad7fb53a3';job=repo.get_by_job_id(jid);session=WorkbenchRepository(repo).get(job['workbench_session_id'])
key='dev21-yunnan-originality-preflight-recovery-v1'
if any(a.get('request_key')==key for a in job.get('preflight_recoveries',[])):raise SystemExit('Already recovered; do not dispatch again')
assert job['status']=='PARTIAL_FAILED' and not job.get('run_refs') and not repo.results(jid)
assert len(job['slots'])==28 and all(s['status']=='FAIL' and s['failure']['exception_type']=='GenerationFailure' and s['failure']['phase']=='unknown' for s in job['slots'])
logs=Path('.runtime/logs/worker.log').read_text().splitlines()
proof=[l for l in logs if '2026-10-27 00:42:' in l and 'GenerationFailure: TEMPLATE_CONTEXT_INVALID:无法读取已确认模板的受信原创性校验文本' in l]
assert len(proof)==28, len(proof)
(r/'yunnan-originality-preflight-trace.txt').write_text('\n'.join(proof))
assert reference_text_for_originality(job['spec_snapshot'])
with repo.psycopg.connect(repo.dsn) as conn,conn.transaction():
 for lock in (job['exam_id'],'workbench:'+session['session_id']):conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(lock,))
 current=conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',(job['exam_id'],)).fetchone()[0]
 state=conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',(session['session_id'],)).fetchone()
 assert current==job and state[0]==session['version'] and state[1]==session['state']
 assert not conn.execute('SELECT 1 FROM generation_job_results WHERE job_id=%s',(jid,)).fetchone()
 assert_retry_frozen(conn,session,job)
 updated=copy.deepcopy(job);updated.setdefault('preflight_recoveries',[]).append({'request_key':key,'prior_slots':copy.deepcopy(job['slots']),
  'reason':'saved scanned OCR omitted from private originality lookup; author never started','trace_evidence':'yunnan-originality-preflight-trace.txt','authorize_generation':True})
 prepare_resume(updated);updated.update(status='QUEUED',version=job['version']+1,completed_slots=0)
 conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s',(json.dumps(updated),job['exam_id']))
 conn.execute('INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,%s) ON CONFLICT DO NOTHING',(jid,f"dispatch:{updated['version']}"))
 ss=copy.deepcopy(session['state']);ss['workflow'].update(stage='generating',summary='已修复原件OCR原创性检查，继续尚未调用的题目。')
 for f in ['failure_reason','failed_stage']:ss['workflow'].pop(f,None)
 ss['task']={'id':jid,'status':'QUEUED','stage':'generation','progress':None}
 conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s',(json.dumps(ss),session['session_id']))
(r/'yunnan-preflight-recovery-receipt.json').write_text(json.dumps({'job_id':jid,'version':updated['version'],'status':'QUEUED','prior_run_refs':job.get('run_refs'),'preflight_failures_preserved':28},indent=2))
print('Recovered same job',jid,updated['version'])
