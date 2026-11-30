"""Trusted bridges into legacy spec/blueprint contracts without hiding original intent."""
import copy
from .catalogue import catalogue, digest, expand
from .confirmation import confirmed_scope


def interpreted_changes(session, values, changes):
    confirmed = confirmed_scope(session, values, values.get('interpretation_id'))
    from services.curriculum import curriculum_service
    nodes = catalogue(curriculum_service.repo.get_chapter_tree(changes['material_id']) or [])
    selection = confirmed.get('curriculum_selection')
    if selection:
        from services.workbench.curriculum_selection import validate_saved
        validate_saved(selection, curriculum_service.repo)
        nodes = selection['catalogue']
        changes['curriculum_selection'] = copy.deepcopy(selection)
    if digest(nodes) != confirmed['catalogue_hash']:
        raise ValueError('教材目录版本已变化，请重新理解要求')
    scope = confirmed['scope']
    changes['taught_scope'] = {'topics': scope['topics'], 'excluded_topics': scope['excluded_topics'],
                              'permitted_methods': [], 'scope_confirmed': True}
    texts = '\n'.join(r['text'] for r in confirmed['requirements'])
    # The full sources and requirements travel privately in the plan, not this capped legacy display field.
    changes['additional_prompt'] = texts if len(texts) <= 4000 else '完整已确认要求见需求包 ' + confirmed['job_id']
    return confirmed


def assert_confirmed_advance(session, changes):
    confirmation = session['state'].get('requirements_confirmation') or {}
    from .input import confirmed_epoch
    if not confirmation or confirmation.get('epoch') != confirmed_epoch(session, confirmation):
        raise ValueError('请先完成AI需求理解并由教师确认，不能直接进入规划')
    from .source_state import source_state
    if confirmation.get('source_state', {}) != source_state(session):
        raise ValueError('补充材料来源已变化，请重新理解并确认')
    permitted = {'curriculum_selection', 'title', 'region', 'stage', 'stage_year', 'grade_label', 'subject_label', 'textbook', 'module', 'material_id', 'taught_scope', 'purpose', 'curriculum_system', 'duration_minutes', 'total_score_x100', 'additional_prompt'}
    if set(changes) - permitted: raise ValueError('业务要求变化需要重新理解并确认')
    if changes.get('curriculum_selection', confirmation.get('curriculum_selection')) != confirmation.get('curriculum_selection'):
        raise ValueError('多教材范围与确认结果不一致')
    texts = '\n'.join(r['text'] for r in confirmation['requirements'])
    prompt = texts if len(texts) <= 4000 else '完整已确认要求见需求包 ' + confirmation['job_id']
    if changes.get('additional_prompt', prompt) != prompt: raise ValueError('命题要求与确认快照不一致')
    expected = {'topics': confirmation['scope']['topics'], 'excluded_topics': confirmation['scope']['excluded_topics'],
                'permitted_methods': [], 'scope_confirmed': True}
    if changes.get('taught_scope', expected) != expected:
        raise ValueError('范围已变化，请重新理解并确认')
    if changes.get('material_id', confirmation['values']['material_id']) != confirmation['values']['material_id']:
        raise ValueError('教材已变化，请重新理解并确认')
    for key in ('total_score_x100', 'duration_minutes', 'purpose', 'module', 'grade_label', 'subject_label'):
        if key in changes and changes[key] != confirmation['values'].get(key):
            raise ValueError('出卷要求已变化，请重新理解并确认')
    return confirmation


def attach_requirements(skeleton, session):
    from services.workbench.native_template_workflow import question_slots
    confirmed = session['state'].get('requirements_confirmation')
    if not confirmed: return skeleton  # Already admitted historical tasks retain their original input.
    mapping = question_slots(session['state']['structure'])
    result = copy.deepcopy(skeleton)
    result['requirements_context'] = copy.deepcopy(confirmed)
    allowed = confirmed['scope']['topics']
    def bind(slot):
        children = slot.get('child_slots') or []
        targets = {slot.get('template_slot_id'), *[c.get('template_slot_id') for c in children]}
        rows = [r for r in confirmed['requirements'] if not r['question_ids']
                or targets.intersection(mapping[qid] for qid in r['question_ids'])]
        slot['teacher_requirement_bindings'] = [{k: copy.deepcopy(v) for k, v in r.items() if k != 'evidence'} for r in rows]
        slot['requirements_scope'] = allowed
        if confirmed.get('curriculum_selection'):
            slot['curriculum_selection'] = copy.deepcopy(confirmed['curriculum_selection'])
        if confirmed.get('budget_enabled'): slot['model_budget_group_id'] = session['exam_id']
        slot['constraints'] = [*slot.get('constraints', []), *[r['text'] for r in rows]]
        poetry = [r for r in rows if r['kind'] == 'recitation' and r['node_ids']]
        if poetry and not children:
            ids = set().union(*(expand(confirmed['catalogue'], r['node_ids']) for r in poetry))
            slot['chinese_binding'] = {'kind': 'poetry', 'allowed_works': [confirmed['catalogue'][key]['title'] for key in ids]}
        for child in children: bind(child)
    for slot in result['slots']: bind(slot)
    return result
