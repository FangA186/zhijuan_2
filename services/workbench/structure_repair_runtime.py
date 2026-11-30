"""Frozen-response instructions and validation for a single isolated binding repair."""
import hashlib
import json


def attach_repair_input(job, bundle, input_data):
    from .structure_repair import repair_plan
    original, plan = job['repair_original_structure'], job['repair_plan']
    from .structure_repair_policy import repair_allowed
    if not repair_allowed(job, job.get('repair_attempt')) or job.get('max_calls') != 1:
        raise ValueError('非法修复预算或尝试次数')
    if repair_plan(original, bundle) != plan: raise ValueError('修复范围或原件已变化')
    feedback = job.get('repair_previous_feedback')
    if feedback:
        from .structure_repair_feedback import previous_candidate_feedback
        if previous_candidate_feedback(original, feedback['candidate'], plan, bundle) != feedback:
            raise ValueError('先前未接受候选或受信诊断已变化')
        input_data['previous_unaccepted_repair'] = feedback
    image_requirements = [{'paragraph_id': pid, 'owner': fact['owner'],
        'required_relationship_ids': fact['relationship_ids'],
        'required_image_count': len(fact['relationship_ids']),
        'required_diagram_kind': fact['diagram_kind'], 'minimum_blank_items': 1}
        for pid, fact in plan.get('image_stem_repairs', {}).items()]
    input_data['binding_repair'] = {'original_structure': original, **plan,
        'required_image_bindings': image_requirements,
        'rules': ['Return the entire original structure. Only the explicitly scoped native_binding_proposal changes below are permitted.',
            'All header/layout/sections/material_groups and other non-proposal structure fields are frozen, except the scoped observation removals below.',
            'Return a NON-NULL native_binding_proposal. Do not replace the existing binding proposal with null.',
            'You may remove old unresolved observations for native_binding_proposal.image_structure, bindings.<paragraph_id>.images for image_stem_repairs paragraphs, inline_mapping or student_section_id only when this repair resolves that scoped issue. Preserve score, duration and all other unresolved items unchanged.',
            'When student_section_anchor_repair is provided, set proposal.student_section_id to that exact existing source boundary; no other proposal metadata may change.',
            'Only editable_paragraph_ids may change selectors under ordinary rules; image_stem_repairs and composite_repairs are the only explicit exceptions.',
            'For each composite_repairs paragraph/part, replace its null with the EXACT provided ordered option selector array. Preserve source option labels and spacing; do not reduce option count or combine A/B as one option.',
            'For each image_stem_repairs paragraph, retain replace action or change mistaken blank action to replace, and set answer_space_for to null; preserve paragraph ID, text-part count and exact source image relationship IDs.',
            'Each required_image_bindings item requires a nonempty images array with exactly one {relationship_id, selector} object per required_relationship_id, plus one matching asset_semantics entry for each selector. Changing action/selectors alone is incomplete.',
            'Nonempty mixed-stem text parts require new public text selectors owned by the proven owner. Never delete source image containers.',
            'Add asset_semantics only for the newly mapped source images. Existing semantics remain frozen; pinyin blank_count and mind_map blank_node_count must be positive.',
            'For ordinary selector changes, owner_targets gives the exact allowed target owners per original owner; never cross unrelated repair families.',
            'Map a public prompt for every missing_owner without deleting questions, scores or answer spaces.',
            'Parent table cells may become independent public text blocks owned by identified children; retain the existing Word table containers.',
            'For shape_repair_owners, REQUIRE ALL retained table text parts mapped as contiguous flat prompt/text indices starting at prompt/0, preserving Word table containers; alternatively prove complete public atom coverage with no missing/extra atoms.',
            'Do not leave sparse table grids, missing headers/cells, prompt index gaps or unbound generated atoms.',
            'Do not invent semantic ownership. If unresolved, preserve the original and fail closed.']}


def guard_repair_result(job, bundle, payload):
    from .structure_repair import validate_repair
    from .native_template_workflow import native_source
    if hashlib.sha256(native_source(bundle)).hexdigest() != job['repair_plan']['source_sha256']:
        raise ValueError('修复原件哈希已变化')
    validate_repair(job['repair_original_structure'], payload, job['repair_plan'], bundle)
