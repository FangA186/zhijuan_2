"""Read back source identity and prepare (never dispatch) the subsequent draft input."""
import json
from pathlib import Path
from tools.local_runtime import load_dotenv
load_dotenv()
from services.draft_first.input import prepare_draft_input
from services.workbench.repository import WorkbenchRepository
from services.template_documents.jobs import ParseJobRepository
from services.template_documents.repository import TemplateDocumentRepository

receipt=json.loads(Path(__file__).with_name('admission.json').read_text())
session=WorkbenchRepository().get(receipt['sid'])
job=ParseJobRepository().get(receipt['job'])
repo=TemplateDocumentRepository()
bundle=repo.get_source_bundle(job['template_id'])
assert job['file_parser']==bundle['file_parser']==repo.get_source_snapshot(job['template_id'])['file_parser']
assert job['status']=='COMPLETED' and job['result_kind']=='layout_outline' and not session['state'].get('structure')
groups=bundle['supplementary']['groups']
assert len(groups)==2 and all(g['complete'] and g['segments'] for g in groups)
assert all(s['supplementary'] and s['context_only'] for g in groups for s in g['segments'])
assert all(not s.get('supplementary') and not s.get('context_only') for s in bundle['segments'])
sel=session['state']['curriculum_selection']
values={'title':'综合作业','duration_minutes':60,'purpose':'practice','region':'泉州市',
        'material_id':sel['textbooks'][0]['material_id'],'curriculum_selection_hash':sel['selection_hash'],
        'reference_question_policy':'strict'}
try:
    prepare_draft_input(session,values)
except ValueError as exc:
    assert '仅参考版式' in str(exc),str(exc)
else:
    raise AssertionError('strict question reuse admitted')
values.update(reference_question_policy='layout_only',content_requirements='听力、口语、读写每部分各两题')
frozen=prepare_draft_input(session,values)
assert frozen['spec']['content_outline']['reference_content_mode']=='layout_only'
assert frozen['spec']['content_outline']['reference_contract']==[]
print(json.dumps({'job':job['job_id'],'status':job['status'],'engine':bundle['file_parser'],
    'headings':job['layout_outline']['headings'],'physical_pages':len(bundle['pages']),
    'primary_blocks':sum(bool(s.get('mineru_type')) for s in bundle['segments']),
    'supplementary_count':len(groups),'supplementary_pages':[len(g['preview_pages']) for g in groups],
    'explicit_layout_only_input':'PASS','draft_dispatched':False},ensure_ascii=False))
