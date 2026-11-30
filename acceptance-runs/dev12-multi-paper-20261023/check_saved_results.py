"""GET-only validation of completed runs. Does not save or adopt a structure."""
import json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.structure_runtime import TemplateStructureRuntime
from services.workbench.structures import validate_structure
from services.workbench.native_template_workflow import compile_proposal
OUT=Path(__file__).resolve().parent
rows=json.loads((OUT/'observations.json').read_text())
r=PostgresJobRepository();reports=[]
for index in (4,5):
    job=r.get_by_job_id(rows[index]['task']['id'])
    assert job['status']=='FAILED' and job['hermes_native_status']=='completed'
    bundle=TemplateDocumentRepository(r).get_source_bundle(job['template_id'])
    result=TemplateStructureRuntime().reconcile(job,bundle,job['hermes_run_id'])
    report={'case':index,'job_id':job['job_id'],'run_id':job['hermes_run_id'],
            'mode':'GET_ONLY_NO_ADOPTION','result':result.status}
    if result.status=='SUCCEEDED':
        payload=validate_structure(result.payload)
        compile_proposal(bundle,payload,payload.get('native_binding_proposal'))
        allowed={p['page'] for p in bundle['pages']}
        def visit(q):
            assert not set(q.get('source_pages',[]))-allowed
            for child in q.get('children',[]):visit(child)
        for section in payload['sections']:
            for question in section['questions']:visit(question)
        report['physical_pages']=sorted(allowed)
        report['strict_validation']='PASS'
    reports.append(report)
(OUT/'saved-response-validation.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2))
print(json.dumps(reports,ensure_ascii=False))
