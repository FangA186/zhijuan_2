"""Render only frozen current content/answers with the new typography policy."""
import copy
import json
import sys
from io import BytesIO
from pathlib import Path
from pypdf import PdfReader

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.local_runtime import load_dotenv
load_dotenv()
from services.api.repositories import PostgresJobRepository
from services.template_search.storage import TemplateFileStore
from services.draft_first.container_binding import compile_container_binding
from services.draft_first.artifact_worker import _docx,_companion_spec
from services.draft_first.render_teacher import teacher_answers_docx
from services.draft_first.template_fonts import apply_font_profile
from services.draft_first.docx_helpers import pdf_from_docx
from services.draft_first.template_quality import check_template_output,source_reference_pdf

job=PostgresJobRepository().get_by_job_id('c0760e20-2432-475c-9181-085fbbd53b71')
data=copy.deepcopy(job['input']);store=TemplateFileStore()
source=store.read(data['layout_binding']['source']['storage_key'])
compiled=compile_container_binding(source,data['content'],data['layout_binding']['compiled']['proposal'])
data['layout_binding']['compiled']=compiled
root=Path(__file__).resolve().parent
(root/'typography.json').write_text(json.dumps(compiled['typography'],ensure_ascii=False,indent=2))
checks={}
for kind in ['student','answer_sheet','teacher_answers']:
    if kind=='teacher_answers':
        raw=teacher_answers_docx(data['content'],_companion_spec(data['spec'],data['layout_binding']),data['scoring'],job['teacher_source'])
    else:
        raw=_docx(kind+'_docx',data,store,True)
    raw=apply_font_profile(raw);pdf=pdf_from_docx(raw)
    (root/(kind+'.docx')).write_bytes(raw);(root/(kind+'.pdf')).write_bytes(pdf)
    document=PdfReader(BytesIO(pdf))
    fonts=sorted({str(f.get_object().get('/BaseFont')) for p in document.pages
                  for f in (p['/Resources'].get('/Font') or {}).values()})
    checks[kind]={'pages':len(document.pages),'fonts':fonts}
    if kind=='student':
        quality=check_template_output(source,raw,data['content'],source_reference_pdf(source),pdf)
        (root/'quality.json').write_text(json.dumps(quality,ensure_ascii=False,indent=2))
        checks[kind]['quality']=quality
(root/'candidate-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
print(json.dumps(checks,ensure_ascii=False))
