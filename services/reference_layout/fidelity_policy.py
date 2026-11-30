"""User-approved major-layout fidelity; no fabricated similarity percentage."""
from math import ceil

STRICT = 'exact_layout_v1'
MAJOR = 'major_layout_v1'
DEFAULT = MAJOR


def resolve(value=None):
    value = value or STRICT  # Historical frozen jobs retain their original contract.
    if value not in {STRICT, MAJOR}: raise ValueError('UNKNOWN_LAYOUT_FIDELITY_POLICY')
    return value


def page_count_allowed(expected, actual, policy=None):
    if resolve(policy) == STRICT: return actual == expected
    return expected > 0 and actual > 0 and abs(actual - expected) <= max(1, ceil(expected * .1))


def description(policy):
    return {'policy': resolve(policy), 'similarity_score': None,
            'preserve': ['content', 'scores', 'options', 'images', 'answer_spaces', 'paper', 'columns'],
            'allow': ['font', 'spacing', 'line_breaks', 'bounded_pagination'] if policy == MAJOR else [],
            'visual_review': 'REQUIRED'}


def identity(snapshot):
    snapshot = dict(snapshot or {})
    resolve(snapshot.pop('fidelity_policy', None))
    return snapshot


def section_geometry(docx):
    from io import BytesIO
    from zipfile import ZipFile
    from lxml import etree as ET
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with ZipFile(BytesIO(docx)) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
    return [tuple(ET.tostring(s.find('w:' + tag, ns), method='c14n') if s.find('w:' + tag, ns) is not None else b''
                  for tag in ('pgSz', 'cols')) for s in root.findall('.//w:sectPr', ns)]
