from tools.local_runtime import load_dotenv
load_dotenv()
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.source_reference_groups import reference_group
from services.template_search.storage import TemplateFileStore
from services.requirements.extract import pdf_text
import pypdfium2 as pdfium

session = WorkbenchRepository().get('6770cf87-6f61-524b-94a3-393a3f6c0f76')
for file in session['files']:
    if file.get('source_purpose') != 'supplementary' or file.get('media_type') != 'application/pdf':
        continue
    group = reference_group(TemplateDocumentRepository().get_source_bundle(file['template_id']), file['id'])
    asset = next(a for a in group['assets'] if a['asset_id'] == file['id'])
    data = TemplateFileStore().read(asset['storage_key'])
    with pdfium.PdfDocument(data) as doc:
        for n, page in enumerate(doc, 1):
            print(n, 'text length', len(page.get_textpage().get_text_bounded()), 'images',
                  [x.get_px_size() for x in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE])])
    print('preview pages', [p.get('page') for p in group.get('preview_pages', [])])
    print('text length', len(pdf_text(data)))

from services.draft_first.input import prepare_draft_input
from services.draft_first.runtime import DraftRuntime, next_request
from services.draft_first.worker import _role_payload
from services.agent_runtime.dsh.scope import scoped_request
from services.agent_runtime.dsh.prompt import build_content_blocks
from services.draft_first.material_readings import accept_reading, next_page

values = dict(title='南安市五年级上册期末测试卷', purpose='formal', duration_minutes=100,
              region='泉州市', reference_question_policy='known_only')
frozen = prepare_draft_input(session, values)
job = {'job_id': 'offline-readback', 'job_kind': 'draft_generation', 'input': frozen, 'attempts': []}
reader = DraftRuntime(adapter=object())
seen = []
while row := next_page(job):
    role, payload = _role_payload(job)
    assert role == 'material_image_reader'
    job['active_request'] = next_request(job, role, payload)
    request = reader._request(job)
    blocks = build_content_blocks(scoped_request(request, 'offline-check'))
    assert len([b for b in blocks if b['type'] == 'image']) == 1
    seen.append(row['pdf_origin']['page'])
    job['material_readings'] = accept_reading(job, row, {
        'asset_id': row['asset_id'], 'status': 'read', 'content': '模拟回包，仅作接线检查'})
assert seen == [1, 2, 3]
role, payload = _role_payload(job)
assert role == 'draft_author' and len([s for s in payload['sources'] if s['id'].startswith('image:')]) == 3
print('PASS real session freeze + 3 native vision requests + simulated replies to author; no dispatch')
