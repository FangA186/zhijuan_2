"""Download exact current artifact IDs and verify bytes, versions and preserved source."""
import json,urllib.request,hashlib,sys
from pathlib import Path
from io import BytesIO
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from pypdf import PdfReader
from docx import Document
from tools.local_runtime import load_dotenv
load_dotenv()
from services.api.repositories import PostgresJobRepository
from services.template_search.storage import TemplateFileStore
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--evidence-dir');args=parser.parse_args()
r=Path(args.evidence_dir) if args.evidence_dir else Path(__file__).resolve().parent
(r/'downloads').mkdir(parents=True,exist_ok=True)
ids=json.loads((r/'final-artifact-job.json').read_text());sid=ids['session_id'];repo=PostgresJobRepository();store=TemplateFileStore()
paper=json.load(urllib.request.urlopen('http://localhost:8000/v1/workbench/sessions/'+sid+'/paper'))
(r/'FINAL-STATE.json').write_text(json.dumps(paper,ensure_ascii=False,indent=2))
job=repo.get_by_job_id(ids['job_id']);old=repo.get_by_job_id('7719ad3f-7223-415c-8332-31a12ed82ead')
results=[]
for a in paper['artifacts']:
 if a['confirmation_id']!=ids['confirmation_id']:continue
 raw=urllib.request.urlopen('http://localhost:8000'+a['download_url']).read()
 assert hashlib.sha256(raw).hexdigest()==a['sha256']
 ext='pdf' if a['kind'].endswith('pdf') else 'docx';path=r/'downloads'/(a['kind']+'.'+ext);path.write_bytes(raw)
 pages=len(PdfReader(BytesIO(raw)).pages) if ext=='pdf' else None
 if ext=='docx':Document(BytesIO(raw))
 results.append({'artifact_id':a['artifact_id'],'kind':a['kind'],'path':str(path.relative_to(r)),
  'sha256':a['sha256'],'bytes':len(raw),'pages':pages,'content_revision':a['content_revision'],'scoring_revision':a['scoring_revision']})
assert len(results)==6
before=json.loads((Path(__file__).resolve().parent/'before-adoption-paper.json').read_text())
with repo.psycopg.connect(repo.dsn) as c:
 spec=c.execute('SELECT spec FROM draft_first_sessions WHERE session_id=%s',(sid,)).fetchone()[0]
 rows=c.execute('SELECT storage_key,sha256 FROM draft_first_artifacts WHERE job_id=%s',('7719ad3f-7223-415c-8332-31a12ed82ead',)).fetchall()
 old_bytes_unchanged=all(hashlib.sha256(store.read(key)).hexdigest()==digest for key,digest in rows)
 versions=c.execute('SELECT kind,layout_revision,binding_revision FROM draft_first_artifacts WHERE job_id=%s',(ids['job_id'],)).fetchall()
summary={'files':results,'content_unchanged':paper['content']==before['content'],'score_items_unchanged':paper['scoring']['items']==before['scoring']['items'],
 'frozen_spec_unchanged':spec==json.loads((Path(__file__).resolve().parent/'before-adoption-paper.json').read_text())['spec'],'answers_identical_to_original_job':job['teacher_source']==old['teacher_source'],
 'old_six_file_bytes_unchanged':old_bytes_unchanged,'artifact_layout_bindings':versions,'access':'actual HTTP downloads; GUI click pending unlock'}
(r/'download-verification.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print({k:v for k,v in summary.items() if k!='files'});print([(x['kind'],x['pages']) for x in results])
