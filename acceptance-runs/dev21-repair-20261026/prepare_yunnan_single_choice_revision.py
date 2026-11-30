"""DRY RUN: compute the single-choice + q28-brief revision for the Yunnan session.

Read-only. Writes only a JSON report under this run directory; no DB mutation,
no binding admission, no model dispatch.
"""
import json
from copy import deepcopy
from pathlib import Path
from tools.local_runtime_config import load_dotenv

load_dotenv()
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.source_choice_revision import (corrected_structure, corrected_template,
                                                       corrected_plan)
from services.workbench.plan_resume_guard import digest

r = Path(__file__).parent
sid = '4b2e0aa7-7229-5295-8274-9a63b08f084a'
repo = PostgresJobRepository()
session = WorkbenchRepository(repo).get(sid)
state = session['state']
job = repo.get_by_job_id(state['workflow']['generation_job_id'])
plan = job['plan_snapshot']

structure, proof = corrected_structure(state)
from services.workbench.template_binding import project_structure
old_projected, old_issues = project_structure(state['structure'])
new_projected, new_issues = project_structure(structure)
old_blocking = {(i['code'], i['message']) for i in old_issues if i.get('blocking')}
new_blocking = {(i['code'], i['message']) for i in new_issues if i.get('blocking')}
if new_blocking - old_blocking:
    raise ValueError(f'NEW_BLOCKING_ISSUES: {sorted(new_blocking - old_blocking)}')
# The q12 figure-details gap already exists in the current version; the revision only
# bumps identity and records it, it must not hide or invent evidence.
template = {**deepcopy(job['spec_snapshot']['confirmed_template']),
            'template_version': job['spec_snapshot']['confirmed_template'].get('template_version', 0) + 1,
            'structure_version': job['spec_snapshot']['confirmed_template'].get('structure_version', 0) + 1,
            'review_items': new_issues}

# q28 material group brief must describe the template's own task shapes.
q28 = next(s for s in plan['slots'] if s['slot_id'] == 'slot_028')
new_brief = ('22分共享材料组：按原卷三段任务命题——(1) 用两组数据对比解读变化、分析不变的依据（4+4分）；'
             '(2) 以区域交通/产业案例说明高质量发展路径（6分）；(3) 完成自我发展行动卡（8分）。')
new_objective = '对照数据看变化与坚持，分析区域发展路径，完成自我发展行动卡'

plan2 = corrected_plan(plan, job['spec_snapshot'], job['spec_snapshot']['confirmed_template'],
                       job['spec_revision'], proof)
# corrected_plan closes every non-kind field; apply the two allowed brief fields after
# re-checking that nothing else differs from the prior plan.
slot = next(s for s in plan2['slots'] if s['slot_id'] == 'slot_028')
slot['design_brief'] = new_brief
slot['objective'] = new_objective
for old, new in zip(plan['slots'], plan2['slots'], strict=True):
    allowed = {'kind', 'source_kind', 'design_brief', 'objective'}
    if {k: v for k, v in old.items() if k not in allowed} != {k: v for k, v in new.items() if k not in allowed}:
        raise ValueError('PLAN_SCOPE_CHANGED')
from services.api.store_state import ExamStoreState
plan2['plan_hash'] = ExamStoreState._plan_hash(plan2)

report = {
    'session': sid, 'session_version': session['version'], 'old_job': job['job_id'],
    'old_job_status': job['status'],
    'old_structure_version': state['structure']['version'],
    'new_structure_version': structure['version'],
    'old_structure_digest': digest(state['structure']),
    'new_structure_digest': digest(structure),
    'corrected_choice_ids': proof['source_question_ids'],
    'proof': {k: proof[k] for k in ('section_ids', 'reason')},
    'template_version': [job['spec_snapshot']['confirmed_template'].get('template_version'),
                         template.get('template_version')],
    'structure_version_field': [job['spec_snapshot']['confirmed_template'].get('structure_version'),
                                template.get('structure_version')],
    'old_plan': [plan['plan_id'], plan['revision'], plan['plan_hash']],
    'new_plan': [plan2['plan_id'], plan2['revision'], plan2['plan_hash']],
    'q28_brief_from': q28['design_brief'], 'q28_brief_to': new_brief,
    'q28_objective_to': new_objective,
    'binding_digest': state['pdf_component_template']['binding']['digest'],
    'binding_structure_digest': state['pdf_component_template']['binding']['structure_digest'],
    'pre_existing_blocking': sorted(old_blocking),
    'new_blocking': sorted(new_blocking),
    'would_invalidate_binding': state['pdf_component_template']['binding']['structure_digest'] != digest(structure),
    'kinds': sorted({s['kind'] for s in plan2['slots']}),
    'single_choice_slots': sum(1 for s in plan2['slots'] if s['kind'] == 'single_choice'),
}
(r / 'yunnan-revision-dryrun.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
(r / 'yunnan-revision-plan.json').write_text(json.dumps(plan2, ensure_ascii=False, indent=2))
(r / 'yunnan-revision-structure.json').write_text(json.dumps(structure, ensure_ascii=False, indent=2))
print(json.dumps(report, ensure_ascii=False, indent=2))
