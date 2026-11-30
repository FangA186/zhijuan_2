"""Rebind unchanged point allocations after purely visual edits."""
from copy import deepcopy
from .scoring import validate_scoring_plan

TEXT_FIELDS = {'header_text', 'footer_text', 'grade_label'}


def scoring_after_format(plan, before, after, diff):
    if not plan or plan.get('content_revision') != before['revision'] or not diff:
        return None
    for change in diff:
        if change['op'] == 'set_format':
            continue
        if change['op'] != 'set_document_format':
            return None
        old, new = change['before'] or {}, change['after'] or {}
        if any(old.get(key) != new.get(key) for key in TEXT_FIELDS):
            return None
    result = deepcopy(plan)
    result.update(revision=plan['revision'] + 1, content_revision=after['revision'])
    if result['status'] == 'CUSTOMER_CONFIRMED':
        result['status'] = 'PROPOSED'
    return validate_scoring_plan(result, after)
