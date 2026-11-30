"""Evidence-only call to the existing isolated backend converter."""
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader
from services.template_documents.source_conversion import docx_to_pdf

root=Path('acceptance-runs/backend-layout-feasibility-20261016/converter/after-fonts')
source=Path('acceptance-runs/native-word-20261016/development-v6/student.docx')
(root/'progress.txt').write_text('backend_converter_import_ready')
raw=source.read_bytes()
pdf=docx_to_pdf(raw,timeout_seconds=85)
(root/'backend-student.pdf').write_bytes(pdf)
reader=PdfReader(root/'backend-student.pdf')
report={'entry':'services.template_documents.source_conversion.docx_to_pdf',
 'source_sha256':hashlib.sha256(raw).hexdigest(),'pages':len(reader.pages),
 'page_sizes':[[float(p.mediabox.width),float(p.mediabox.height)] for p in reader.pages],
 'api_or_job_called':False,'source_bytes_unchanged':source.read_bytes()==raw}
(root/'backend-student.json').write_text(json.dumps(report,indent=2))
(root/'progress.txt').write_text('backend_converter_completed')
print(json.dumps(report))
