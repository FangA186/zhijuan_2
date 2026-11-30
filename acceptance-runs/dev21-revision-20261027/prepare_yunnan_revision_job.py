"""READ-ONLY: prepare (but do not dispatch) the Yunnan single-choice + q28 revision job.

Writes only JSON reports under this directory. No DB mutation, no outbox row,
no model call. The frozen PDF component binding is rebased onto the corrected
structure using the source-caption proof, then re-frozen.
"""
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from tools.local_runtime_config import load_dotenv
load_dotenv()
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.source_choice_revision import (corrected_structure, corrected_template,
                                                       corrected_plan)
from services.workbench.pdf_component_rebase import rebase_structure
from services.workbench.pdf_component_workflow import freeze_pdf_components
from services.workbench.plan_resume_guard import digest
from services.workbench.template_binding import project_structure
from services.api.store_state import ExamStoreState

HERE = Path(__file__).parent
SID = '4b2e0aa7-7229-5295-8274-9a63b08f084a'
Q28_BRIEF = ('22分共享材料组：按原卷三段任务命题——(1) 用两组数据对比解读变化、分析不变的依据（4+4分）；'
             '(2) 以区域交通/产业案例说明高质量发展路径（6分）；(3) 完成自我发展行动卡（8分）。')
Q28_OBJECTIVE = '对照数据看变化与坚持，分析区域发展路径，完成自我发展行动卡'

repo = PostgresJobRepository()
session = WorkbenchRepository(repo).get(SID)
state = session['state']
job = repo.get_by_job_id(state['workflow']['generation_job_id'])
structure, proof = corrected_structure(state)
projected, issues = project_structure(structure)
old_projected, old_issues = project_structure(state['structure'])
blocking = {(i['code'], i['message']) for i in issues if i.get('blocking')}
old_blocking = {(i['code'], i['message']) for i in old_issues if i.get('blocking')}
if blocking - old_blocking:
    raise ValueError(f'NEW_BLOCKING_ISSUES: {sorted(blocking - old_blocking)}')
# corrected_template() refuses any blocking issue; this exam already carries the
# pre-existing q12 figure-details gap, so keep it visible in review_items instead
# of hiding it, matching the earlier dry run.
# The confirmed template identity stays unchanged (the confirmation record still
# authorizes rendering); only the frozen structure projection moves.
template = deepcopy(job['spec_snapshot']['confirmed_template'])
from services.exam.template_structure import safe_template_structure
template_snapshot = {**deepcopy(job['plan_snapshot']['template_snapshot']),
                     'structure': safe_template_structure(projected)}
plan = corrected_plan(job['plan_snapshot'], job['spec_snapshot'], template_snapshot,
                      job['spec_revision'], proof)
slot = next(s for s in plan['slots'] if s['slot_id'] == 'slot_028')
slot['design_brief'], slot['objective'] = Q28_BRIEF, Q28_OBJECTIVE
plan['plan_hash'] = ExamStoreState._plan_hash(plan)
for old, new in zip(job['plan_snapshot']['slots'], plan['slots'], strict=True):
    allowed = {'kind', 'source_kind', 'design_brief', 'objective'}
    if {k: v for k, v in old.items() if k not in allowed} != {k: v for k, v in new.items() if k not in allowed}:
        raise ValueError('PLAN_SCOPE_CHANGED')

state2 = deepcopy(state)
state2['structure'] = structure
state2['pdf_component_template']['binding'] = rebase_structure(
    state['pdf_component_template']['binding'], state['structure'], structure, proof)
bundle = TemplateDocumentRepository(repo).get_source_bundle(structure['template_id'])
frozen = freeze_pdf_components(state2, bundle)

now = datetime.now(timezone.utc).isoformat()
job2 = deepcopy(job)
for stale in ('plan_resume_authorization', 'native_layout_overlay'):
    job2.pop(stale, None)
job2.update(job_id=str(uuid4()), revision=plan['revision'], status='QUEUED', version=1,
            total_slots=len(plan['slots']), completed_slots=0, tokens_used=None,
            estimated_cost_cny=None, usage_status='UNKNOWN', started_at=None, updated_at=now,
            slots=[{**deepcopy(s), 'status': 'PENDING'} for s in plan['slots']], logs=[],
            spec_snapshot={**deepcopy(job['spec_snapshot']), 'confirmed_template': template},
            plan_snapshot=deepcopy(plan), reference_layout_snapshot=frozen,
            workbench_session_id=SID)

assert frozen['structure_digest'] == digest(structure)
assert frozen['component_digest'] == state2['pdf_component_template']['binding']['digest']
assert job2['plan_snapshot']['template_snapshot']['structure'] == safe_template_structure(projected)
assert {s['slot_id'] for s in job2['slots']} == {s['slot_id'] for s in job['slots']}

report = {
    'session': SID, 'session_version': session['version'], 'old_job': job['job_id'],
    'old_job_status': job['status'], 'new_job_id': job2['job_id'],
    'structure_version': [state['structure']['version'], structure['version']],
    'structure_digest': [digest(state['structure']), digest(structure)],
    'template_version': template['template_version'],
    'plan_revision': [job['plan_snapshot']['revision'], plan['revision']],
    'plan_hash': [job['plan_snapshot']['plan_hash'], plan['plan_hash']],
    'revision_reason': 'source-proven single_choice metadata + q28 brief aligned to source task shapes',
    'proof': proof,
    'pre_existing_blocking': sorted(m for _, m in old_blocking),
    'new_blocking': sorted(m for _, m in blocking),
    'binding': {'old_digest': state['pdf_component_template']['binding']['digest'],
                'new_digest': state2['pdf_component_template']['binding']['digest'],
                'old_structure_digest': state['pdf_component_template']['binding']['structure_digest'],
                'new_structure_digest': state2['pdf_component_template']['binding']['structure_digest']},
    'frozen_layout': frozen,
    'kinds': sorted({s['kind'] for s in plan['slots']}),
    'single_choice_slots': sum(1 for s in plan['slots'] if s['kind'] == 'single_choice'),
    'planned_calls': len(plan['slots']),
    'dispatch_requires_authorization': True,
    'mutations': 0,
}
HERE.joinpath('yunnan-revision-job.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
HERE.joinpath('yunnan-revision-job-snapshot.json').write_text(json.dumps(job2, ensure_ascii=False, indent=2))
print(json.dumps({k: v for k, v in report.items() if k not in ('proof', 'frozen_layout')},
                 ensure_ascii=False, indent=2))
