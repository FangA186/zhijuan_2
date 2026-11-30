"""Read-only compiler reproduction of retained candidates."""
import json,traceback
from pathlib import Path
from services.api.settings import settings
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.native_binding_compile import compile_initial_binding
from services.workbench.native_template_workflow import native_source
from services.workbench.native_binding_diagnostics import binding_diagnostics
out=Path(__file__).parent
for name in ['chinese','math8']:
 j=json.loads((out/f'{name}-repair-job.json').read_text());b=TemplateDocumentRepository().get_source_bundle(j['template_id'])
 try:
  record=compile_initial_binding(b,j['native_frozen_structure'],j['native_candidate'],normalization=j['source_normalization'])
  print(name,'PASS')
 except Exception:
  print(name);traceback.print_exc()
 source=native_source(b,normalization=j['source_normalization'])
 facts=binding_diagnostics(source,j['native_frozen_structure'],j['native_candidate'])
 (out/f'{name}-binding-diagnostics.json').write_text(json.dumps(facts,ensure_ascii=False,indent=2))
 print(str(facts)[:3000])
