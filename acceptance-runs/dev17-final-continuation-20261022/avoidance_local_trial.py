"""Apply only the user's two authorized local presentation changes to the joint draft."""
from pathlib import Path
import json
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.reference_layout.native_collision_avoidance import apply_authorized_avoidance
from services.template_documents.source_conversion import docx_to_pdf
r=PostgresJobRepository();s=WorkbenchRepository(r).get('0bda5b49-128a-58fc-ae63-612936d9509e');out=Path(__file__).resolve().parent
source=(out/'private-raw-source.docx').read_bytes();candidate=(out/'joint-student.docx').read_bytes()
flow=json.loads((out/'joint-render-report.json').read_text())['native_source_lineboxes']
data,report=apply_authorized_avoidance(source,candidate,s['state']['native_template']['manifest'],flow)
(out/'avoidance-student.docx').write_bytes(data);pdf=docx_to_pdf(data);(out/'avoidance-student.pdf').write_bytes(pdf)
(out/'avoidance-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
import pypdfium2 as pdfium
pages=out/'avoidance-pages';pages.mkdir(exist_ok=True)
for i,page in enumerate(pdfium.PdfDocument(pdf),1):page.render(scale=1.5).to_pil().save(pages/f'page-{i}.png')
print('rendered',report['status'])
