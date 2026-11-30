"""Answer semantics depend on content/scores, not layout or confirmation identity."""
from copy import deepcopy


def answer_dependencies(frozen):
    if not isinstance(frozen.get('confirmation_id'), str) or not frozen['confirmation_id']:
        return None
    result = {key: deepcopy(frozen.get(key)) for key in ('content', 'scoring', 'spec', 'assets')}
    if not all(isinstance(result[key], dict) for key in ('content', 'spec', 'assets')):
        return None
    result['spec'].pop('layout_preferences', None)
    if isinstance(result['scoring'], dict):
        # A reconfirmation creates a new immutable scoring revision while retaining
        # every actual scoring item. Only lifecycle fields are excluded.
        if result['scoring'].get('status') not in {'PROPOSED', 'CUSTOMER_CONFIRMED', 'NOT_APPLICABLE'}:
            return None
        result['scoring'].pop('revision', None)
        result['scoring'].pop('status', None)
    return result
