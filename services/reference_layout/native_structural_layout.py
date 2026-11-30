"""Preserve source writing rules and keep only short, contiguous leaf option blocks."""
import re
from lxml import etree as ET
from .native_model import NS, q
from .native_selectors import flatten_selectors

SAFE_RULE = re.compile(r'[\s_＿]*\Z')
MAX_CHAIN_PARAGRAPHS = 8


def preserve_source_answer_rule(paragraph, entry):
    """Keep existing safe rules, stripping every mixed source label or answer word."""
    if entry.get('action') != 'blank' or not entry.get('answer_space_for'):
        return False
    if any(child.tag not in {q('pPr'), q('r')} for child in paragraph):
        return False
    for run in paragraph.findall('w:r', NS):
        if any(child.tag not in {q('rPr'), q('t')} for child in run):
            return False
    source_text = ''.join(paragraph.xpath('.//w:t/text()', namespaces=NS))
    if SAFE_RULE.fullmatch(source_text) is not None:
        return True
    if '_' not in source_text and '＿' not in source_text:
        return False
    for text_node in paragraph.findall('w:r/w:t', NS):
        text_node.text = ''.join(character for character in (text_node.text or '')
                                 if character in '_＿' or character.isspace())
    return True


def _leaf_questions(questions):
    leaves = {}
    def visit(question):
        children = question.get('children') or []
        if children:
            for child in children:
                visit(child)
        else:
            leaves[question['local_id']] = question
    for question in questions:
        visit(question)
    return leaves


def _paragraph_kind(node, entry, components, aliases, leaves):
    if node.tag != q('p') or not entry or entry.get('action') != 'replace' or entry.get('images'):
        return None
    if node.find('w:pPr/w:sectPr', NS) is not None or node.xpath('.//w:br[@w:type="page"]', namespaces=NS):
        return None
    page_break = node.find('w:pPr/w:pageBreakBefore', NS)
    if page_break is not None and page_break.get(q('val'), '1') not in {'0', 'false', 'off'}:
        return None
    selectors = flatten_selectors(entry.get('selectors') or [])
    if not selectors:
        return None
    owners, targets, roles = set(), set(), set()
    for selector in selectors:
        role = (components.get(selector) or {}).get('role')
        target = aliases.get(selector)
        if role not in {'question_stem', 'option'} or not isinstance(target, str) or '/' not in target:
            return None
        owner, path = target.split('/', 1)
        if owner not in leaves or not leaves[owner].get('options'):
            return None
        if not path.startswith('prompt/' if role == 'question_stem' else 'option/'):
            return None
        owners.add(selector.split('/', 1)[0])
        targets.add(owner)
        roles.add(role)
    if len(owners) != 1 or len(targets) != 1:
        return None
    return (next(iter(owners)), next(iter(targets))), roles


def _set_keep_next(paragraph, enabled):
    properties = paragraph.find('w:pPr', NS)
    if properties is None:
        properties = ET.Element(q('pPr'))
        paragraph.insert(0, properties)
    keep = properties.find('w:keepNext', NS)
    if keep is None:
        keep = ET.SubElement(properties, q('keepNext'))
    keep.set(q('val'), '1' if enabled else '0')


def keep_leaf_options_with_stem(root, paragraphs, manifest, questions, components, aliases):
    """Only original adjacent body paragraphs can form a bounded same-owner chain.

    Run before exclusions, so a removed source paragraph cannot bridge a chain.
    Tables, blank bindings, shared material, composite headings and owner changes
    terminate it. The final option explicitly ends the keepNext chain.
    """
    if not isinstance(components, dict) or not isinstance(aliases, dict):
        return 0
    leaves = _leaf_questions(questions)
    entries = {paragraphs[entry['paragraph_id']]: entry for entry in manifest['entries']}
    chains, chain, previous = [], [], None
    def finish():
        if (2 <= len(chain) <= MAX_CHAIN_PARAGRAPHS and 'question_stem' in chain[0][1]
                and any('option' in roles for _, roles in chain[1:])):
            seen_option = False
            for _, roles in chain:
                if seen_option and 'question_stem' in roles:
                    return
                seen_option = seen_option or 'option' in roles
            chains.append(list(chain))
    for node in root.find('w:body', NS):
        kind = _paragraph_kind(node, entries.get(node), components, aliases, leaves)
        key = kind[0] if kind is not None else None
        if key is None or key != previous:
            finish()
            chain.clear()
        if kind is not None:
            chain.append((node, kind[1]))
        previous = key
    finish()
    for chain in chains:
        for index, (paragraph, _) in enumerate(chain):
            _set_keep_next(paragraph, index < len(chain) - 1)
    return len(chains)
