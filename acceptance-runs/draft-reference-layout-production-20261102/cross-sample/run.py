"""Live model/container regression in an isolated DB using another supplied DOCX."""
from pathlib import Path
import sys,os,json
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from tools.local_runtime import load_dotenv
load_dotenv()
from psycopg.conninfo import make_conninfo
os.environ['DATABASE_URL']=make_conninfo(os.environ['DATABASE_URL'],dbname='zhijuan_layout_it_20261102')
os.environ['ZHIJUAN_SKIP_DOTENV']='1'
from services.api.repositories import PostgresJobRepository
from services.draft_first.repository import DraftRepository
from services.template_search.storage import TemplateFileStore
from services.draft_first.layout_profile import build_layout_preferences
from services.draft_first.layout_worker import run_layout_job
from services.draft_first.repository_base import now
from services.workbench.repository import WorkbenchRepository
from tests.draft_fixture import node
from PIL import Image,ImageDraw
from io import BytesIO
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--source',default='shijuan/三年级英语.docx');parser.add_argument('--output-dir')
args=parser.parse_args()
source=Path(args.source).read_bytes()
store=TemplateFileStore();jobs=PostgresJobRepository();drafts=DraftRepository(jobs)
sid=WorkbenchRepository().create('isolated-docx-layout-'+uuid4().hex)
image=Image.new('RGB',(320,180),'white');ImageDraw.Draw(image).polygon([(160,20),(30,150),(290,150)],fill='#215aa8')
buf=BytesIO();image.save(buf,format='PNG');asset=store.save('isolated-layout-'+sid,'public-figure.png',buf.getvalue())
nodes=[node('reading','section',None,0,'Reading'),node('r-q','question','reading',0,'Describe the figure.'),node('r-img','image','r-q',0),node('r-space','answer_space','r-q',1,'Answer:\n________________'),node('words','section',None,1,'Words'),node('w-q','question','words',0,'Complete the table.'),node('w-table','paragraph','w-q',0,'| Word | Meaning |\n| --- | --- |\n| apple | ______ |\n| blue | ______ |'),node('writing','section',None,2,'Writing'),node('new-writing','question','writing',0,'Write three sentences about your school.'),node('writing-space','answer_space','new-writing',0,'\n'.join(['_'*80]*3))]
nodes[2]['asset']={'asset_id':asset['asset_id'],'sha256':asset['sha256'],'media_type':'image/png','alt_text':'A blue triangle'}
content={'schema_version':1,'mode':'draft_first_v1','revision':1,'title':'English layout regression sample','status':'EDITABLE_DRAFT','completeness_issues':[],'nodes':nodes}
source_asset=store.save('isolated-layout-'+sid,'source.docx',source)
preferences=build_layout_preferences({'template_id':'cross-docx'},docx_bytes=source,source_refs={'template_id':'cross-docx','original_sha256':source_asset['sha256']})
id=str(uuid4());job={'job_id':id,'exam_id':'draft-layout:'+id,'session_id':sid,'job_kind':'draft_layout','status':'QUEUED','stage':'layout','version':1,'created_at':now(),'updated_at':now(),'started_at':None,'attempts':[],'usage':{},'input':{'content':content,'source':source_asset,'spec':{'title':content['title'],'duration_minutes':60},'preferences':preferences,'scoring':None,'assets':{asset['asset_id']:asset}}}
with jobs.psycopg.connect(jobs.dsn) as conn:drafts._insert_job(conn,job)
r=Path(args.output_dir) if args.output_dir else Path(__file__).resolve().parent
r.mkdir(parents=True,exist_ok=True)
(r/'run.json').write_text(json.dumps({'job_id':id,'session_id':sid,'database':'zhijuan_layout_it_20261102','source':args.source},ensure_ascii=False,indent=2))
print('started',id,flush=True)
run_layout_job(id,repository=jobs)
finished=jobs.get_by_job_id(id)
(r/'result.json').write_text(json.dumps(finished,ensure_ascii=False,indent=2))
print('finished',finished['status'],finished.get('error'),flush=True)
