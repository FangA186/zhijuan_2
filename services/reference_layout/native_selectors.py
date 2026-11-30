"""Finite native selectors and mechanically verified source option delimiters."""
import re

from .native_model import parts
from .native_circled_selectors import prompt_composite, source_circled_layout, render_circled
from .native_inline_choices import inline_choice_selectors, source_inline_choices, render_inline_choices

OPTION = re.compile(r'([^/]+)/option/([A-Da-d])/0\Z')
SINGLE_OPTION = re.compile(r'([^/]+)/option/([A-Da-d])/[0-9]+\Z')
LABEL = re.compile(r'(?<![A-Za-z])([A-Da-d])([ \u00a0\u3000\t]*[．.、][ \u00a0\u3000]*)')
SPACE = re.compile(r'[ \u00a0\u3000]{2,}\Z')


def selector_atoms(value):
    from .native_embedded_gaps import gap_composite
    if gap_composite(value): return value
    if value is None:
        return []
    if isinstance(value, str) and value:
        return [value]
    if prompt_composite(value):
        return value
    if inline_choice_selectors(value):
        return value
    if not isinstance(value, list) or not 2 <= len(value) <= 4:
        raise ValueError('NATIVE_COMPOSITE_SELECTOR_INVALID')
    matches = [OPTION.fullmatch(item) if isinstance(item, str) else None for item in value]
    if (any(match is None for match in matches)
            or len({match[1] for match in matches}) != 1
            or len(set(value)) != len(value)):
        raise ValueError('NATIVE_COMPOSITE_SELECTOR_INVALID')
    letters = [match[2] for match in matches]
    if letters != [chr(ord(letters[0]) + index) for index in range(len(letters))]:
        raise ValueError('NATIVE_COMPOSITE_SELECTOR_ORDER_INVALID')
    return value


def flatten_selectors(selectors):
    return [atom for value in selectors for atom in selector_atoms(value)]


def source_option_layout(text, selector):
    """Return only source label prefixes and safe whitespace, never source prose.

    Composite options must exhaust the explicit case-preserving A-D/a-d labels in this text part.
    String option selectors preserve labels when the source has one matching label.
    """
    atoms = selector_atoms(selector)
    composite = isinstance(selector, list)
    pattern = OPTION if composite else SINGLE_OPTION
    matches = [pattern.fullmatch(atom) for atom in atoms]
    if not matches or any(match is None for match in matches):
        return None
    if not composite:
        leading = LABEL.match(text.lstrip())
        if leading and leading[1] == matches[0][2] and text.lstrip()[leading.end():].strip():
            return [(text[:len(text)-len(text.lstrip())] + leading[0], '')]
    labels = list(LABEL.finditer(text))
    wanted = [match[2] for match in matches]
    if (len(labels) == len(wanted) == 1 and labels[0][1].lower() == wanted[0].lower()
            and labels[0][1] != wanted[0]):
        raise ValueError('NATIVE_OPTION_SOURCE_CASE_MISMATCH')
    if [match[1] for match in labels] != wanted or not labels or text[:labels[0].start()].strip():
        if composite:
            raise ValueError('NATIVE_COMPOSITE_SOURCE_LABELS_INVALID')
        return None
    result = []
    for index, label in enumerate(labels):
        separator = ''
        if index + 1 < len(labels):
            prior = text[label.end():labels[index + 1].start()]
            whitespace = SPACE.search(prior)
            if whitespace is None or not prior[:whitespace.start()].strip():
                raise ValueError('NATIVE_COMPOSITE_SOURCE_SPACING_INVALID')
            separator = whitespace[0]
        elif not text[label.end():].strip():
            raise ValueError('NATIVE_COMPOSITE_SOURCE_CONTENT_INVALID')
        prefix = (text[:label.start()] if index == 0 else '') + label[0]
        result.append((prefix, separator))
    return result


def validate_source_selector(node, selectors):
    groups = parts(node)
    if len(groups) != len(selectors):
        raise ValueError('NATIVE_INLINE_BINDING_REQUIRED')
    for group, selector in zip(groups, selectors, strict=True):
        text = ''.join(item.text or '' for item in group)
        from .native_embedded_gaps import gap_composite, source_gap_layout
        if source_gap_layout(text, selector) is not None: pass
        elif inline_choice_selectors(selector): source_inline_choices(text, selector)
        elif prompt_composite(selector): source_circled_layout(text, selector)
        else: source_option_layout(text, selector)


def render_selector(text, selector, consume, question_labels=None, *, numbering_roles=None, numbered=None):
    from .native_embedded_gaps import source_gap_layout, render_gaps
    if source_gap_layout(text, selector) is not None: return render_gaps(text, selector, consume)
    if inline_choice_selectors(selector):
        if numbered is not None and numbering_roles and selector[0] in numbering_roles:
            numbered.add(selector[0])
        return render_inline_choices(text, selector, consume, question_labels, numbering_roles)
    if prompt_composite(selector):
        return render_circled(text, selector, consume, numbering_roles, numbered, question_labels)
    atoms = selector_atoms(selector)
    question_prefix = ''
    if isinstance(selector, str) and SINGLE_OPTION.fullmatch(selector):
        match = re.match(r'^(\s*\(\s*\)\s*(\d+)[.．、]\s*)(?=[A-Da-d][.．、])', text)
        if match:
            from .native_printed_labels import identity
            if identity((question_labels or {}).get(selector.split('/')[0])) != ('main', match[2]):
                raise ValueError('NATIVE_OPTION_QUESTION_LABEL_MISMATCH')
            question_prefix, text = match[1], text[match.end():]
    layout = source_option_layout(text, selector)
    if layout is None:
        generated = consume(atoms[0], 'text') if atoms else ''
        from .native_printed_labels import preserve_question_label
        return preserve_question_label(text, selector, generated, question_labels or {})
    values = []
    for atom, (prefix, separator) in zip(atoms, layout, strict=True):
        generated = consume(atom, 'text')
        redundant = LABEL.match(generated.lstrip())
        wanted_letter = SINGLE_OPTION.fullmatch(atom)[2]
        if redundant and redundant[1].lower() == wanted_letter.lower() and redundant[1] != wanted_letter:
            raise ValueError('NATIVE_OPTION_GENERATED_CASE_MISMATCH')
        if redundant and redundant[1] == wanted_letter:
            remainder = generated.lstrip()[redundant.end():]
            if remainder.strip():
                generated = remainder
        values.append(prefix + generated + separator)
    return question_prefix + ''.join(values)
