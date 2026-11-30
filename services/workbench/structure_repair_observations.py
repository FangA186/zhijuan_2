"""Only stale native-binding observations may be removed after a scoped repair."""
import re


def removable_observation(item, plan):
    field = item.get('field')
    if field == 'native_binding_proposal.student_section_id':
        return bool(plan.get('student_section_anchor_repair'))
    if field == 'native_binding_proposal.inline_mapping':
        return bool(plan.get('composite_repairs'))
    scoped_images = {f'native_binding_proposal.bindings.{pid}.images'
        for pid in plan.get('image_stem_repairs', {})}
    if field in scoped_images:
        return True
    if field == 'native_binding_proposal.image_structure':
        reason = item.get('reason', '')
        def mentions(value): return bool(re.search(r'(?<![\w-])' + re.escape(value) + r'(?![\w-])', reason))
        return any(mentions(fact['owner']) or any(mentions(rid) for rid in fact['relationship_ids'])
            for fact in plan.get('image_stem_repairs', {}).values())
    return False


def validate_observations(original, repaired, plan):
    before, after = original.get('unresolved', []), repaired.get('unresolved', [])
    remaining = iter(before)
    for item in after:
        if not any(old == item for old in remaining):
            raise ValueError('修复不得新增或改写未确认事项')
    expected = [item for item in before if not removable_observation(item, plan)]
    actual = [item for item in after if not removable_observation(item, plan)]
    if actual != expected:
        raise ValueError('修复不得删除分值、时长等非绑定未确认事项')
