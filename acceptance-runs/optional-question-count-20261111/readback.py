from tools.local_runtime import load_dotenv
load_dotenv()
from services.workbench.repository import WorkbenchRepository
from services.draft_first.input import prepare_draft_input
from services.draft_first.layout_only_input import layout_only_author_payload

session = WorkbenchRepository().get('8f7700f4-fed8-5a9e-8ef2-69eecbcc6e4a')
values = {'title':'南安市英语五年级试卷', 'region':'泉州市', 'duration_minutes':60,
          'purpose':'practice', 'reference_question_policy':'layout_only'}
frozen = prepare_draft_input(session, values)
assert not frozen['values'].get('content_requirements')
assert frozen['spec']['content_outline']['reference_contract'] == []
payload = layout_only_author_payload({'spec':frozen['spec'], 'sources':frozen['sources'],
                                      'reference_structure':frozen['structure']})
assert payload['reference_usage']['allow_ai_question_count_planning']
assert any(s['id'].startswith('file:') for s in frozen['sources'])
assert any('pdf_origin' in r for r in frozen['vision'])
print('PASS current session input without manual counts, supplementary text and PDF vision retained')
