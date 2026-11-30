"""Read-only source probe evidence for native table-line capacity failures."""
import json
from pathlib import Path
from io import BytesIO
from pypdf import PdfReader
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.reference_layout.native_source_flow_probe import make_flow_probe,flow_line_facts,exact_flow_steps
from services.reference_layout.native_linebox_probe import package
from services.reference_layout.native_linebox_flow import document_columns
from services.reference_layout.native_model import NS
from services.template_documents.source_conversion import docx_to_pdf
r=PostgresJobRepository();s=WorkbenchRepository(r).get('2caa7e20-2390-566b-a36f-91e718a6bc4e');j=r.get_by_job_id('31189a7e-ebda-4976-b91e-3102a5a108e0');ctx,src=native_render_context(s,j,r.results(j['job_id']));files,root=package(src);ids=[f'xml-p{i+1}' for i in range(len(root.findall('.//w:p',NS)))];probe,allowed=make_flow_probe(src,ids);pdf=docx_to_pdf(probe);out=Path(__file__).parent;(out/'math8-source-probe.pdf').write_bytes(pdf)
f=flow_line_facts(pdf,allowed,document_columns(files,root),exact_flow_steps(src,ids));target=['xml-p40','xml-p41','xml-p46','xml-p47','xml-p65'];result={p:f.get(p) for p in target};result['annotations']=[]
for i,page in enumerate(PdfReader(BytesIO(pdf)).pages):
 for item in page.get('/Annots',[]):
  a=item.get_object();u=(a.get('/A') or {}).get('/URI','')
  if str(u).split(':')[-1] in target:result['annotations'].append({'page':i,'uri':u,'rect':[float(x) for x in a['/Rect']]})
(out/'math8-source-flow-measurements.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
