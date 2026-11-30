"""Prepare a narrow source-proven single-choice correction without replanning.

This pure preparation does not approve content, mutate a frozen job, or dispatch
models. The caller must archive old versions and commit all identities by CAS.
"""
from copy import deepcopy
from uuid import uuid4
from datetime import datetime,timezone
from .plan_resume_guard import digest
from .template_binding import project_structure
from services.api.store_state import ExamStoreState


def corrected_structure(state):
    old=state['structure'];binding=state['pdf_component_template']['binding'];sections=[]
    for row in binding['furniture']:
        proof=row.get('proof') or {}
        if row.get('field')=='section_heading' and '只有一项是符合题目要求的' in proof.get('source_caption',''):
            sections.append(proof['section_id'])
    if not sections:raise ValueError('SOURCE_SINGLE_CHOICE_CAPTION_REQUIRED')
    new=deepcopy(old);changed=[]
    for section in new['sections']:
        if section['id'] not in sections:continue
        for question in section['questions']:
            if question.get('children') or question['kind'] not in {'single_choice','multiple_choice'}:
                raise ValueError('SOURCE_SINGLE_CHOICE_SECTION_AMBIGUOUS')
            if question['kind']=='multiple_choice':
                changed.append(question['id']);question['kind']='single_choice'
    if not changed:raise ValueError('SOURCE_SINGLE_CHOICE_ALREADY_CORRECT')
    new['version']=old['version']+1
    return new,{'section_ids':sections,'source_question_ids':changed,'original_structure_digest':digest(old),
        'corrected_structure_digest':digest(new),'source_binding_digest':binding['digest'],
        'reason':'Original section explicitly requires exactly one option; correct parser metadata only.'}


def corrected_template(current,structure):
    projected,issues=project_structure(structure)
    if any(i.get('blocking') for i in issues):raise ValueError('SOURCE_CHOICE_PROJECTION_INCOMPLETE')
    updated=deepcopy(current);updated.update(template_version=current['template_version']+1,
        structure_version=current['structure_version']+1,structure=projected,review_items=issues)
    return updated


def corrected_plan(old_plan,spec,template_snapshot,spec_revision,proof):
    plan=deepcopy(old_plan);plan.update(plan_id=str(uuid4()),revision=old_plan['revision']+1,
        plan_revision=old_plan['plan_revision']+1,spec_revision=spec_revision,canonical_spec=deepcopy(spec),
        template_snapshot=deepcopy(template_snapshot),created_at=datetime.now(timezone.utc).isoformat(),
        confirmed=False,confirmed_by=None,confirmed_at=None,
        planning_source='source_semantic_correction',planning_summary='复用已有考点、分值和题序；只纠正原件已明确的单选类型。')
    plan['source_semantic_revision']={'prior_plan_id':old_plan['plan_id'],'prior_plan_hash':old_plan['plan_hash'],'proof':deepcopy(proof)}
    for slot in plan['slots']:
        if slot['section_id'] in proof['section_ids']:
            if slot['kind'] not in {'single_choice','multiple_choice'}:raise ValueError('SOURCE_CHOICE_PLAN_KIND_CONFLICT')
            slot.update(kind='single_choice',source_kind='single_choice')
    # Explicit closure: all other educational decisions remain exactly frozen.
    for old,new in zip(old_plan['slots'],plan['slots'],strict=True):
        if {k:v for k,v in old.items() if k not in {'kind','source_kind'}}!={k:v for k,v in new.items() if k not in {'kind','source_kind'}}:
            raise ValueError('SOURCE_CHOICE_PLAN_SCOPE_CHANGED')
    plan['plan_hash']=ExamStoreState._plan_hash(plan)
    return plan
