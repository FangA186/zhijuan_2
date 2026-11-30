"""Prepare actual private reference requests without dispatching any model."""
from tools.local_runtime import load_dotenv
load_dotenv()
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.source_reference_groups import reference_group
from services.workbench.structure_runtime import TemplateStructureRuntime
from services.agent_runtime.dsh.scope import scoped_request
from services.agent_runtime.dsh.prompt import build_content_blocks
from tools.scoped_output_schema import schema_for_input

session = WorkbenchRepository().get('6770cf87-6f61-524b-94a3-393a3f6c0f76')
files = [f for f in session['files'] if f['kind'] == 'original']
for file in files:
    bundle = TemplateDocumentRepository().get_source_bundle(file['template_id'])
    group = reference_group(bundle, file['id'])
    # The authorized existing notification supplies a PDF probe in memory only.
    # Persisted purposes and the real session are untouched.
    if file.get('media_type') == 'application/pdf':
        group = {**group, 'pages': group.get('preview_pages', []),
                 'assets': [{**a, 'source_purpose': 'template'} if a['role']=='original' else a
                            for a in group['assets']],
                 'segments': [{**s, 'context_only': False} for s in group['segments']]}
    elif file.get('source_purpose') == 'supplementary':
        continue
    job = {'template_id': file['template_id'], 'job_id': 'offline-reference-check',
           'deadline_utc': '2099-01-01T00:00:00Z'}
    request = TemplateStructureRuntime(adapter=object())._request(job, group)
    context = request.input_payload['input']
    blocks = build_content_blocks(scoped_request(request, 'offline'))
    count = sum(b['type'] == 'image' for b in blocks)
    schema = schema_for_input(request.role, context)
    assert count == len(group['pages']) > 0
    assert 'visual_readings' in schema['required']
    print(file['media_type'], 'pages',len(group['pages']),'visual inputs',count,'coverage required',True)
print('PASS; no model dispatch or session mutation')
