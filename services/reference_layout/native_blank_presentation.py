"""Restore a frozen table blank identifier without changing public question atoms."""
import hashlib
import re
from .native_model import parts, q

VERSION = 'native-response-blank-presentation.v1'
SOURCE_IDENTIFIER = re.compile(r'[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]\Z')
UNDERSCORE_BLANK = re.compile(r'[ \t\u00a0\u3000_＿]+\Z')


def present_response_blanks(paragraph, entry, values, components, report=None):
    """Only equivalent empty markers change, after their public atom was consumed.

    A source-proven response_blank identifies an unfilled student slot. A new
    underscore-only value carries the same empty-slot meaning and no identifier
    or substantive prose. Restore the one original circled identifier in its
    existing table cell, preserving source width, font and paragraph topology.
    Mixed text, explicit generated identifiers and images never enter this rule.
    """
    if (not isinstance(components, dict) or entry.get('action') != 'replace'
            or entry.get('images') or next(paragraph.iterancestors(q('tc')), None) is None):
        return values
    groups = parts(paragraph)
    selectors = entry.get('selectors', [])
    if len(groups) != len(values) or len(selectors) != len(values):
        raise ValueError('NATIVE_RESPONSE_BLANK_PART_COVERAGE_INVALID')
    result, records = list(values), []
    for index, (group, selector, value) in enumerate(zip(groups, selectors, values, strict=True)):
        if not isinstance(selector, str) or selector.startswith('context/'): continue
        semantic = components.get(selector) or {}
        if semantic.get('role') != 'response_blank' or semantic.get('table_coordinates') is None: continue
        source = ''.join(node.text or '' for node in group)
        if not SOURCE_IDENTIFIER.fullmatch(source.strip()): continue
        if (not isinstance(value, str) or not UNDERSCORE_BLANK.fullmatch(value)
                or not any(character in '_＿' for character in value)):
            continue
        result[index] = source
        digest = lambda text: hashlib.sha256(text.encode()).hexdigest()
        records.append({'selector': selector, 'paragraph_id': entry['paragraph_id'],
            'role': 'response_blank', 'source': 'frozen_source_single_circled_table_blank',
            'equivalence': 'unfilled_student_response_placeholder',
            'source_text_sha256': digest(source), 'generated_text_sha256': digest(value),
            'rendered_text_sha256': digest(result[index]), 'public_atom_consumed_once': True,
            'candidate_content_changed': False})
    if records and report is not None:
        proof = report.setdefault('response_blank_presentation', {'version': VERSION, 'representations': []})
        proof['representations'].extend(records)
    return result
