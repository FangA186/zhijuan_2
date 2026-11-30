"""Versioned HTTP adoption/export; preserves answers and logs the GUI evidence gap."""
import json
from pathlib import Path
import urllib.request
from hashlib import sha256
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--evidence-dir');parser.add_argument('--tag',default='20261102')
args=parser.parse_args();r=Path(args.evidence_dir) if args.evidence_dir else Path(__file__).resolve().parent
r.mkdir(parents=True,exist_ok=True)
if (r/'final-artifact-job.json').exists():
    raise SystemExit('This evidence directory already has an export job; inspect it instead of repeating mutations.')
sid='7d194647-93a7-559a-8f5c-3d53af3c348d';base='http://localhost:8000/v1/workbench/sessions/'+sid

def get(path=''):
    return json.load(urllib.request.urlopen(base+path,timeout=20))

def post(path,payload,key):
    (r/(key+'-request.json')).write_text(json.dumps(payload,ensure_ascii=False,indent=2))
    req=urllib.request.Request(base+path,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Idempotency-Key':key},method='POST')
    result=json.load(urllib.request.urlopen(req,timeout=30))
    (r/(key+'-response.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    return result

before=get('/paper');(r/'before-adoption-paper.json').write_text(json.dumps(before,ensure_ascii=False,indent=2))
job=json.loads((r/'current-preview-job.json').read_text())['job_id']
paper=post('/layout-jobs/'+job+'/adopt',{'target_version':get()['version']},'adopt-reference-layout-'+args.tag)
assert paper['content']==before['content']
confirmed=post('/customer-confirmations',{'target_version':get()['version'],'content_revision':paper['content']['revision'],
    'base_scoring_revision':paper['scoring']['revision'],'scoring_not_applicable':False,'dispositions':[]},'confirm-reference-layout-'+args.tag)
confirmation=confirmed['result']['confirmation_id']
# Read-only preflight using the exact production cache predicate. No new answer run
# is authorized by this script if the saved source cannot be reused.
from tools.local_runtime import load_dotenv
load_dotenv()
from services.draft_first.repository import DraftRepository
from services.draft_first.cached_teacher_source import cached_teacher_source
repo=DraftRepository()
with repo.psycopg.connect(repo.dsn) as conn:
    spec,cr,sr=repo._draft(conn,sid);state=repo._session(conn,sid)[2]
    frozen={'spec':spec,'content':repo._content(conn,sid,cr),'scoring':repo._scoring(conn,sid,sr),
        'confirmation_id':confirmation,'assets':{f['id']:{'storage_key':f.get('storage_key'),'sha256':f.get('sha256')}
        for f in state.get('files',[]) if f.get('storage_key')}}
    reused=cached_teacher_source(conn,sid,frozen)
    if not reused:raise RuntimeError('Existing answer source did not pass reuse checks; export not started')
    receipt={'reused_from':reused['teacher_source_reused_from'],
        'answers_sha256':sha256(json.dumps(reused['teacher_source'],sort_keys=True,ensure_ascii=False).encode()).hexdigest()}
(r/'answer-reuse-preflight.json').write_text(json.dumps(receipt,indent=2))
kinds=['student_docx','student_pdf','answer_sheet_docx','answer_sheet_pdf','teacher_answers_docx','teacher_answers_pdf']
result=post('/artifact-jobs',{'target_version':get()['version'],'confirmation_id':confirmation,'kinds':kinds,
    'authorize_model':True},'reference-six-files-'+args.tag)
(r/'final-artifact-job.json').write_text(json.dumps({'job_id':result['job_id'],'session_id':sid,'confirmation_id':confirmation},indent=2))
print('layout',paper['layout']['selected'],'content_revision',paper['content']['revision'],'scoring_revision',confirmed['scoring']['revision'])
print('answers reused from',receipt['reused_from'],'artifact job',result['job_id'])
