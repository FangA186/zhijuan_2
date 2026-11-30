"""Compare source and current student paragraph coordinates, not merely page counts."""
import json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_baseline import student_source_package
from services.reference_layout.native_linebox_probe import package
from services.reference_layout.native_source_flow_probe import make_flow_probe,flow_anchors
from services.reference_layout.native_linebox_flow import document_columns
from services.reference_layout.native_linebox_pdf import unchanged_probe
from services.template_documents.source_conversion import docx_to_pdf
r=PostgresJobRepository();s=WorkbenchRepository(r).get('0a541003-528a-5507-ac83-2b9c2d27ffdc');j=r.get_by_job_id(s['state']['workflow']['generation_job_id']);c,source=native_render_context(s,j,r.results(j['job_id']));m=c['native_template']['manifest'];excluded={e['paragraph_id'] for e in m['entries'] if e['action']=='exclude'};ids=[p for p in source_tree(source)[1] if p not in excluded];source=student_source_package(source,m)
files,root=package(source);columns=document_columns(files,root);out=Path(__file__).parent;measurements=[]
for raw in [source,(out/'math9-student.docx').read_bytes()]:
 marked,allowed=make_flow_probe(raw,ids);pdf=docx_to_pdf(raw);probe=docx_to_pdf(marked);unchanged_probe(pdf,probe);measurements.append(flow_anchors(probe,allowed,columns))
a,b=measurements;rows=[]
for e in m['entries']:
 pid=e['paragraph_id']
 if pid in a and pid in b and abs(a[pid]['top']-b[pid]['top'])>.5:
  rows.append({'paragraph_id':pid,'selectors':e['selectors'],'source':a[pid],'actual':b[pid],'top_delta':round(b[pid]['top']-a[pid]['top'],3)})
(out/'math9-position-deltas-local.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2));print([(x['paragraph_id'],x['top_delta']) for x in rows])
