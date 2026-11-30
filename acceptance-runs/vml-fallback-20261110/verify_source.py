"""Exercise request preparation for the preserved upload without executing an agent."""
import json

from tools.local_runtime import load_dotenv

load_dotenv()
from services.template_documents.jobs import ParseJobRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.structure_runtime import TemplateStructureRuntime

jobs = ParseJobRepository()
job = jobs.get('9eb2b41b-beda-4c9d-9ffd-6b6b990f80c8')
bundle = TemplateDocumentRepository(jobs.jobs).get_source_bundle(job['template_id'])
request = TemplateStructureRuntime(adapter=object())._request(job, bundle)
prepared = request.input_payload['input']
capability = prepared['native_capability']
assert bundle['complete'] and not bundle['errors']
assert capability['mode'] == 'STRUCTURE_ONLY' and not capability['native_binding_supported']
assert len(prepared['source_segments']) == sum(not s.get('context_only') for s in bundle['segments'])
assert prepared['native_structure_only']['native_binding_proposal'] is None
print(json.dumps({'mode':capability['mode'], 'pages': len(bundle['pages']),
                  'source_segments':len(prepared['source_segments']), 'legacy_images':capability['legacy_image_anchors'],
                  'review':capability['status'], 'provider_calls':0}, ensure_ascii=False))
