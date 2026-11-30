"""Recognize only bounded, whole-part public metadata before the first printed main question."""
import re
from decimal import Decimal
from services.reference_layout.native_manifest import source_tree, native_source_inventory
from services.reference_layout.native_model import parts
from services.reference_layout.native_printed_labels import MAIN

ELEMENTS = set(('H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn '
    'Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu '
    'Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am '
    'Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og').split())
TERM = re.compile(r'20\d{2}\s*[-－—]\s*20\d{2}\s*学年度\s*第[一二三123]\s*学期\Z')
METRICS = re.compile(r'分值\s*[:：]\s*(\d{1,3}(?:\.\d{1,2})?)\s*分\s*时间\s*[:：]\s*(\d{1,3})\s*分钟\Z')
MASS = re.compile(r'([A-Z][a-z]?)\s*[-－—:：]\s*(\d{1,3}(?:\.\d{1,3})?)')
NEW_SELECTORS = {'context/seat_label', 'context/academic_term', 'context/exam_metrics', 'context/atomic_masses'}


def atomic_masses(text):
    match = re.fullmatch(r'可能用到的相对原子质量\s*[:：]\s*(.+)', text)
    if not match: return None
    body, end, values = match[1], 0, []
    for token in MASS.finditer(body):
        if not re.fullmatch(r'[\s,，;；、]*', body[end:token.start()]): return None
        symbol, value = token[1], Decimal(token[2])
        if symbol not in ELEMENTS or not 0 < value <= 300: return None
        if any(row['element'] == symbol for row in values): return None
        values.append({'element': symbol, 'mass': format(value.normalize(), 'f')})
        end = token.end()
    if not 1 <= len(values) <= 24 or not re.fullmatch(r'[\s,，;；、]*', body[end:]): return None
    return values


def identify_part(text, structure):
    title = (structure.get('header') or {}).get('title')
    if isinstance(title, str) and title.strip() and text == title:
        return 'context/title', {}
    if text == '座号：': return 'context/seat_label', {}
    if TERM.fullmatch(text): return 'context/academic_term', {}
    metrics = METRICS.fullmatch(text)
    if metrics and 0 < Decimal(metrics[1]) <= 999 and 0 < int(metrics[2]) <= 999:
        return 'context/exam_metrics', {}
    masses = atomic_masses(text)
    if masses: return 'context/atomic_masses', {'public_atomic_masses': masses}
    return None


def source_prelude_parts(source, structure, *, recognition_version=3):
    _, paragraphs = source_tree(source)
    inventory = {p['paragraph_id']: p for p in native_source_inventory(source)['paragraphs']}
    result, selectors, before_main = [], set(), True
    from .native_section_context import section_context
    from .native_atomic_context import atomic_paragraph_parts
    from services.reference_layout.native_manifest import digest
    for pid, paragraph in paragraphs.items():
        if inventory[pid].get('mirror_of'): continue
        texts = [''.join(n.text or '' for n in group).strip() for group in parts(paragraph)]
        atomic = atomic_paragraph_parts(texts) if before_main else None
        for index, text in enumerate(texts):
            found = atomic.get(index) if atomic is not None else section_context(text, structure)
            if not found and before_main and recognition_version >= 3:
                from .native_form_prelude import identify_form_prelude
                found = identify_form_prelude(text, structure)
            if not found and (before_main or text.startswith('第')):
                from .native_exam_prelude import identify
                found = identify(text, structure, recognition_version=recognition_version)
            if not found and MAIN.match(text): before_main = False
            if not found and before_main and atomic is None: found = identify_part(text, structure)
            if not found: continue
            selector, fields = found
            if selector in selectors: raise ValueError('NATIVE_PRELUDE_CONTEXT_AMBIGUOUS')
            selectors.add(selector)
            result.append({'paragraph_id': pid, 'part_index': index, 'selector': selector,
                           'text_digest': digest(text), **fields})
    return result
