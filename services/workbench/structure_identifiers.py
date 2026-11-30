"""Disambiguate section/question namespaces without guessing any question reference."""
from collections import Counter
from copy import deepcopy


def normalize_duplicate_section_ids(payload):
    """A repeated section id is a naming defect, never a reason to drop a real section."""
    value = deepcopy(payload)
    sections = value.get('sections') if isinstance(value, dict) else None
    if not isinstance(sections, list):
        return value
    occupied = {section.get('id') for section in sections
                if isinstance(section, dict) and isinstance(section.get('id'), str)}
    seen = set()
    for index, section in enumerate(sections, 1):
        if not isinstance(section, dict):
            continue
        section_id = section.get('id')
        if isinstance(section_id, str) and section_id and section_id not in seen:
            seen.add(section_id)
            continue
        base = section_id if isinstance(section_id, str) and section_id else f'section_{index}'
        candidate = base if base == f'section_{index}' else f'{base}_{index}'
        suffix = 0
        while candidate in occupied:
            suffix += 1
            candidate = f'{base}_{index}_{suffix}'
        section['id'] = candidate
        occupied.add(candidate)
        seen.add(candidate)
    return value


def normalize_section_question_collisions(payload):
    value = deepcopy(payload)
    if not isinstance(value, dict) or value.get('native_binding_proposal') is not None:
        return value
    sections, groups = value.get('sections'), value.get('material_groups')
    if not isinstance(sections, list) or not isinstance(groups, list):
        return value
    questions = []
    def visit(question):
        if not isinstance(question, dict):
            return
        questions.append(question)
        for child in question.get('children', []) if isinstance(question.get('children'), list) else []:
            visit(child)
    for section in sections:
        if not isinstance(section, dict) or not isinstance(section.get('questions'), list):
            return value
        for question in section['questions']:
            visit(question)
    ids = [q.get('id') for q in questions]
    if any(not isinstance(qid, str) for qid in ids) or any(n > 1 for n in Counter(ids).values()):
        return value  # Repeated question IDs may have ambiguous references; do not infer.
    section_ids = {s.get('id') for s in sections if isinstance(s.get('id'), str)}
    occupied = set(ids) | section_ids | {g.get('id') for g in groups if isinstance(g, dict) and isinstance(g.get('id'), str)}
    replacements = {}
    for index, question in enumerate(questions, 1):
        old = question['id']
        if old not in section_ids:
            continue
        candidate = f'question_{index:04d}'
        suffix = 0
        while candidate in occupied:
            suffix += 1
            candidate = f'question_{index:04d}_{suffix}'
        replacements[old] = candidate
        occupied.add(candidate)
        question['id'] = candidate
    for group in groups:
        if isinstance(group, dict) and isinstance(group.get('question_ids'), list):
            group['question_ids'] = [replacements.get(qid, qid) if isinstance(qid, str) else qid
                                     for qid in group['question_ids']]
    return value
