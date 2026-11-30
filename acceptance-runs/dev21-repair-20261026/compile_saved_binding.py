import json,sys,traceback
from pathlib import Path
from services.api.settings import settings
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.native_binding_compile import compile_initial_binding
out=Path(__file__).parent
name,file=sys.argv[1:];job=json.loads((out/file).read_text())
try:
 record=compile_initial_binding(TemplateDocumentRepository().get_source_bundle(job['template_id']),job['native_frozen_structure'],job['native_candidate'],normalization=job['source_normalization'])
 (out/f'{name}-local-compiled.json').write_text(json.dumps(record,ensure_ascii=False,indent=2));print(name,'PASS')
except Exception:traceback.print_exc()
