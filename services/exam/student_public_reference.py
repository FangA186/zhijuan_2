"""Finite parsed public reference numbers, never source prose or arbitrary metadata."""
from decimal import Decimal, InvalidOperation
from services.workbench.native_prelude_facts import ELEMENTS


def atomic_masses(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 24:
        raise ValueError('STUDENT_ATOMIC_REFERENCE_INVALID')
    result, seen = [], set()
    for item in value:
        if not isinstance(item, dict) or set(item) != {'element', 'mass'}:
            raise ValueError('STUDENT_ATOMIC_REFERENCE_INVALID')
        element, raw = item['element'], item['mass']
        if element not in ELEMENTS or element in seen or not isinstance(raw, str) or len(raw) > 8:
            raise ValueError('STUDENT_ATOMIC_REFERENCE_INVALID')
        try: mass = Decimal(raw)
        except InvalidOperation as exc: raise ValueError('STUDENT_ATOMIC_REFERENCE_INVALID') from exc
        if not mass.is_finite() or not 0 < mass <= 300:
            raise ValueError('STUDENT_ATOMIC_REFERENCE_INVALID')
        seen.add(element)
        result.append({'element': element, 'mass': format(mass.normalize(), 'f')})
    return result
