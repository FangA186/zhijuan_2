"""Initial source bindings must represent actual finite choices, not invented IDs."""
import re
from services.reference_layout.native_selectors import flatten_selectors


def is_choice_leaf(question):
    from .template_binding import _SOURCE_KIND_MAP
    kind = question.get('kind')
    return not question.get('children') and _SOURCE_KIND_MAP.get(kind, kind) in {'single_choice', 'multiple_choice'}


def validate_initial_choices(structure, bindings, *, shared_choice_owners=()):
    questions = {}
    def visit(question):
        questions[question['id']] = question
        for child in question.get('children', []): visit(child)
    for section in structure['sections']:
        for question in section['questions']: visit(question)
    actual = {}
    for entry in bindings:
        for selector in flatten_selectors(entry['selectors']) + flatten_selectors(list(entry['images'].values())):
            pieces = selector.split('/')
            if len(pieces) < 3 or pieces[1] != 'option': continue
            question = questions.get(pieces[0]) or {}
            if not is_choice_leaf(question):
                raise ValueError('NATIVE_INITIAL_CHOICE_OWNER_INVALID')
            if not re.fullmatch(r'[A-Da-d]', pieces[2]):
                raise ValueError('NATIVE_INITIAL_CHOICE_ID_INVALID')
            actual.setdefault(pieces[0], set()).add(pieces[2])
    for owner, question in questions.items():
        if not is_choice_leaf(question): continue
        if owner in shared_choice_owners and not actual.get(owner): continue
        letters = sorted(actual.get(owner, set()))
        if not 2 <= len(letters) <= 4 or letters not in [list('ABCD'[:len(letters)]), list('abcd'[:len(letters)])]:
            raise ValueError('NATIVE_INITIAL_CHOICE_COVERAGE_REQUIRED:' + owner)
