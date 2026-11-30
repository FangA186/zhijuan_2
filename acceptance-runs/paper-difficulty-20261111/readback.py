from tools.local_runtime import load_dotenv
load_dotenv()
from services.workbench.repository import WorkbenchRepository
from services.draft_first.input import prepare_draft_input
from services.draft_first.worker import _role_payload

session = WorkbenchRepository().get('8f7700f4-fed8-5a9e-8ef2-69eecbcc6e4a')
for level in ['easy','medium','hard','competition']:
    values = {'title':'南安市英语五年级试卷','region':'泉州市','duration_minutes':60,
              'purpose':'formal','reference_question_policy':'layout_only','difficulty_level':level}
    frozen = prepare_draft_input(session,values)
    assert frozen['spec']['difficulty_level'] == level
    readings = {r['asset_id']:[] for r in frozen['vision'] if 'pdf_origin' in r}
    role,payload = _role_payload({'job_kind':'draft_generation','input':frozen,'material_readings':readings})
    assert role == 'draft_author' and payload['spec']['difficulty_level'] == level
    print('PASS',level,'normal input frozen and author payload contains selected level; no dispatch')
