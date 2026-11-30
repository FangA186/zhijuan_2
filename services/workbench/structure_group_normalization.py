"""Complete redundant inverse links only from explicitly declared group membership.

This does not infer a shared passage or merge questions. The unchanged strict
validator still rejects unknown IDs, duplicate membership and conflicting links.
"""
from copy import deepcopy


def complete_declared_membership(payload):
    """A question that declares a group id belongs to that group, even when the
    model listed only its children. No shared passage is inferred."""
    groups = {group['id']: group for group in payload.get('material_groups') or []
              if isinstance(group, dict) and isinstance(group.get('id'), str)
              and isinstance(group.get('question_ids'), list)}
    declared = []
    def visit(question):
        if not isinstance(question, dict):
            return
        qid, gid = question.get('id'), question.get('material_group_id')
        if isinstance(qid, str) and isinstance(gid, str) and gid in groups:
            declared.append((gid, qid))
        for child in question.get('children') or []:
            visit(child)
    for section in payload.get('sections') or []:
        if isinstance(section, dict):
            for question in section.get('questions') or []:
                visit(question)
    by_group = {}
    for gid, qid in declared:
        by_group.setdefault(gid, []).append(qid)
    for gid, extra in by_group.items():
        ids = groups[gid]['question_ids']
        groups[gid]['question_ids'] = [qid for qid in extra if qid not in ids] + ids
    return payload


def normalize_declared_groups(payload):
    if not isinstance(payload, dict):
        return payload
    value = deepcopy(payload)
    groups, sections = value.get('material_groups'), value.get('sections')
    if not isinstance(groups, list) or not isinstance(sections, list):
        return value
    memberships = {}
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get('id'), str):
            return value
        ids = group.get('question_ids')
        if not isinstance(ids, list) or any(not isinstance(qid, str) for qid in ids):
            return value
        for qid in ids:
            memberships.setdefault(qid, set()).add(group['id'])

    def visit(question):
        if not isinstance(question, dict):
            return
        qid = question.get('id')
        declared = memberships.get(qid, set()) if isinstance(qid, str) else set()
        if len(declared) == 1 and question.get('material_group_id') is None:
            question['material_group_id'] = next(iter(declared))
        children = question.get('children')
        if isinstance(children, list):
            for child in children:
                visit(child)

    for section in sections:
        if isinstance(section, dict) and isinstance(section.get('questions'), list):
            for question in section['questions']:
                visit(question)
    return value
