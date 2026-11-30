"""Full atomic-reference paragraphs split only at proven source text/tab boundaries."""
import re
from .native_prelude_facts import atomic_masses

PREFIX = re.compile(r'可能用到的相对原子质量\s*[:：]\s*')
BASE = 'context/atomic_masses'


def atomic_paragraph_parts(texts):
    nonempty = [(index, text) for index, text in enumerate(texts) if text.strip()]
    if not nonempty or PREFIX.match(nonempty[0][1]) is None: return None
    if atomic_masses(' '.join(text for _, text in nonempty)) is None:
        raise ValueError('NATIVE_ATOMIC_PARAGRAPH_NOT_PROVEN')
    result = {}
    first = nonempty[0][0]
    for index, text in nonempty:
        header = PREFIX.match(text)
        if header:
            values = atomic_masses(text) if text[header.end():].strip() else []
        else:
            values = atomic_masses('可能用到的相对原子质量：' + text)
        if values is None: raise ValueError('NATIVE_ATOMIC_PART_BOUNDARY_UNSUPPORTED')
        selector = BASE if index == first else BASE + '/part/' + str(index)
        result[index] = (selector, {'public_atomic_masses': values, 'is_header': header is not None})
    return result


def is_atomic_selector(selector):
    return selector == BASE or isinstance(selector, str) and selector.startswith(BASE + '/part/')
