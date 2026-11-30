"""Complete or withhold scores the model could not make consistent.

Nothing is invented: an equal split is only applied when the source section total
divides evenly across equally unknown questions. Any remaining disagreement keeps
the section total open (null) so the teacher-facing completion step asks for it,
instead of a structure that claims a wrong score.
"""


def _leaves(question):
    children = question.get('children') or []
    if children:
        result = []
        for child in children:
            result.extend(_leaves(child))
        return result
    return [question]


def normalize_score_closure(payload):
    if not isinstance(payload, dict):
        return payload
    sections = payload.get('sections')
    if not isinstance(sections, list):
        return payload
    for section in sections:
        if not isinstance(section, dict) or not isinstance(section.get('questions'), list):
            continue
        leaves = [leaf for question in section['questions'] for leaf in _leaves(question)]
        if not leaves:
            continue
        total = section.get('score_x100')
        if not isinstance(total, int) or isinstance(total, bool) or total <= 0:
            section['score_x100'] = None
            continue
        known = [leaf.get('score_x100') for leaf in leaves]
        if all(value is None for value in known):
            if total % len(leaves) == 0:
                share = total // len(leaves)
                for leaf in leaves:
                    leaf['score_x100'] = share
            continue
        if all(isinstance(value, int) and not isinstance(value, bool) and value > 0
               for value in known) and sum(known) != total:
            section['score_x100'] = None
    return payload
