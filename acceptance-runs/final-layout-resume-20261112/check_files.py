from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import json
import re
from lxml import etree as E
from docx import Document
from docx.oxml.ns import qn
from tools.local_runtime import load_dotenv
load_dotenv()
from services.api.repositories import PostgresJobRepository
from services.template_search.storage import TemplateFileStore
from services.draft_first.template_inventory import template_inventory

job=PostgresJobRepository().get_by_job_id(json.loads(Path(__file__).with_name('rebuild-admission.json').read_text())['job_id'])
assert job['status']=='COMPLETED',job.get('error')
store=TemplateFileStore()
root=Path('.runtime/final-layout-resume-20261112')
root.mkdir(exist_ok=True,parents=True)
source=store.read(job['input']['source']['storage_key'])
for asset in job['result']['previews']:
    extension='pdf' if asset['media_type']=='application/pdf' else 'docx'
    (root/f'preview.{extension}').write_bytes(store.read(asset['storage_key']))
output=(root/'preview.docx').read_bytes()
doc=Document(BytesIO(output))
text=''.join(t.text or '' for t in doc.element.iter(qn('w:t')))
assert '等级' in text
assert not re.search(r'第\s*\d+\s*题',text)
source_doc=Document(BytesIO(source))
def seal(d):
    return next(p for p in d.element.iter(qn('w:p'))
                if ''.join((t.text or '') for t in p.iter(qn('w:t'))).strip()=='密封线内不得答题')
def signature(p):
    return [(n.tag,n.text) for n in p.iter() if n.tag in {qn('w:t'),qn('w:tab')}]
assert signature(seal(source_doc))==signature(seal(doc))
cloze=next(table for table in doc.tables if table.cell(0,0).text.strip()=='33.')
assert len(cloze.rows)==6 and len(cloze.columns)==4
assert [cloze.cell(0,i).text for i in range(1,4)]==['A. bike','B. bus','C. car']
with ZipFile(BytesIO(output)) as archive:
    for name in archive.namelist():
        if name.startswith('word/footer') and name.endswith('.xml'):
            xml=E.fromstring(archive.read(name))
            assert xml.find('.//'+qn('w:jc')).get(qn('w:val'))=='center'
print('PASS exact seal text/tab sequence, grade field, plain numbering, 6 horizontal cloze rows, centered footers')
print('quality',job['result']['quality'])
print('model attempts',len(job['attempts']))
import pypdfium2 as pdfium
with pdfium.PdfDocument((root/'preview.pdf').read_bytes()) as pdf:
    for index,page in enumerate(pdf,1):
        page.render(scale=1).to_pil().save(root/f'page-{index}.png')
