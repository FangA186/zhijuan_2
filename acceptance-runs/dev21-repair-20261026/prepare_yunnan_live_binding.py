"""Prepare current source-bound metadata; no database admission or model dispatch."""
import json
from pathlib import Path
from services.api.settings import settings
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.pdf_component_prepare import prepare_pdf_components
r=Path(__file__).parent;s=WorkbenchRepository().get('4b2e0aa7-7229-5295-8274-9a63b08f084a');bundle=TemplateDocumentRepository().get_source_bundle(s['state']['structure']['template_id'])
def read(name):return json.loads((r/name).read_text())
record=prepare_pdf_components(s,bundle,read('yunnan-component-candidate.json'),read('yunnan-source-correction-recipes.json'),read('yunnan-flowchart-recipes.json'),read('yunnan-reviewed-furniture-manifest.json'))
(r/'yunnan-prepared-live-binding.json').write_text(json.dumps({'session_version':s['version'],'record':record},ensure_ascii=False,indent=2))
print('PREPARED',s['version'],record['binding']['digest'])
