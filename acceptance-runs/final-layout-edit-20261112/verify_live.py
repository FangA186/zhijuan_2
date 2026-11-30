import json
from io import BytesIO
from pathlib import Path
from docx import Document
from pypdf import PdfReader
from services.draft_first.document import apply_proposal, restore_revision
from services.draft_first.validation import validate_document
root=Path('.runtime/final-layout-edit-live-20261112')
before=json.loads((root/'before.json').read_text())
after=json.loads((root/'after.json').read_text())
result=json.loads((root/'result.json').read_text())
assert result['status']=='SUCCEEDED'
validate_document(after)
restored=restore_revision([before,after],1)
assert restored['nodes']==before['nodes'] and restored['revision']==3
doc=Document(root/'modified.docx')
text='\n'.join(p.text for p in doc.paragraphs)
assert '请检查所有作答后再交卷' in text and '请删除这条旧说明' not in text
paragraph=next(p for p in doc.paragraphs if '8+7' in p.text)
assert paragraph.runs[0].font.size.pt==12 and paragraph.paragraph_format.line_spacing==1.2
pdf=PdfReader(root/'modified.pdf')
assert len(pdf.pages)>0
print('PASS one real AI reply applied: add/change/delete/style, DOCX/PDF output, restore revision')
print('usage',result['usage'])
