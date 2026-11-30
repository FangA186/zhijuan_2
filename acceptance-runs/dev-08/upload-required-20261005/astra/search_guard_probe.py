"""Independent no-network entrypoint guards; worker repository is explicitly synthetic."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))
from services.template_search.policy import SearchDisabled
from services.template_search.job_service import TemplateSearchJobService
from services.template_search.hermes_runtime import HermesTemplateSearchRuntime
from services.template_search.search_tool import search_bound_job
from services.template_search.read_tool import read_bound_url
from services.template_search.worker import run_search_job

class Never:
    def __getattr__(self,name):
        raise AssertionError('External or repository access attempted: '+name)

checks=[]
def blocked(name,action):
    try:
        action()
    except SearchDisabled as error:
        checks.append({'name':name,'status':'PASS','code':error.code})
    else:
        raise AssertionError(name+' not blocked')

blocked('service before admission',lambda:TemplateSearchJobService.__new__(TemplateSearchJobService).start('independent-key',{}))
blocked('runtime before container',lambda:HermesTemplateSearchRuntime.__new__(HermesTemplateSearchRuntime).run({},Never(),Never()))
blocked('search tool before reservation/provider',lambda:search_bound_job(Never(),'not-used','query'))
blocked('read tool before fetch',lambda:read_bound_url(Never(),Never(),'not-used','https://example.org'))
class Queued:
    cancelled=False
    def get(self,job_id):return {'job_id':job_id,'status':'QUEUED'}
    def calls(self,job_id):return []
    def cancel(self,job_id):self.cancelled=True
queued=Queued()
with patch('services.template_search.worker.TemplateSearchJobRepository',return_value=queued):
    run_search_job('synthetic-queued',repository=Never(),runtime=Never())
assert queued.cancelled
checks.append({'name':'legacy queued worker cancels without runtime use','status':'PASS','repository':'synthetic in-memory only'})
record={'executor':'gpt-6-astra high','status':'PASS','checks':checks,'model_calls':0,
        'live_db_writes':0,'limitation':'Worker branch is isolated with synthetic repository; real HTTP/no-outbox checked separately.'}
p=Path(__file__).resolve().parent/'search-guard-probe.json'
p.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(record,ensure_ascii=False))
