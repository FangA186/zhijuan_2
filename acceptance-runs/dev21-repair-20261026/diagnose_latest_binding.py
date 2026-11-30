"""Retain the latest settled candidate and inspect its exact source anchors."""
import json,sys,traceback
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.native_template_workflow import native_source
from services.workbench.native_source_scaffolding import normalize_scaffolding
from services.workbench.native_parent_material import normalize_parent_material
from services.workbench.native_inline_choice_binding import normalize_inline_choices
from services.workbench.native_binding_diagnostics import binding_diagnostics
from services.reference_layout.native_semantics import source_facts
out=Path(__file__).parent;name,job_id=sys.argv[1:]
j=PostgresJobRepository().get_by_job_id(job_id);assert j['status']=='FAILED'
(out/f'{name}-latest-binding-job.json').write_text(json.dumps(j,ensure_ascii=False,indent=2))
b=TemplateDocumentRepository().get_source_bundle(j['template_id']);source=native_source(b,normalization=j['source_normalization']);st=j['native_frozen_structure']
c=normalize_inline_choices(source,st,normalize_parent_material(source,st,normalize_scaffolding(source,st,j['native_candidate'])))
d=binding_diagnostics(source,st,c,limit=100);(out/f'{name}-latest-binding-diagnostics.json').write_text(json.dumps(d,ensure_ascii=False,indent=2));facts=source_facts(source)
print(name,d['failure_count'])
for row in d['failures']:print(row, facts.get(row.get('paragraph_id'),{}).get('parts'))
