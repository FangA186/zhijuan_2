"""Admit missing option atoms only in uniquely numbered, source-proven containers."""
from copy import deepcopy
import re
from collections import Counter
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import NS, parts
from services.reference_layout.native_selectors import source_option_layout, LABEL
from services.reference_layout.question_labels import label_candidate


def composite_scope(source, structure, proposal):
    _, paragraphs = source_tree(source)
    groups, group = [], []
    for pid, node in paragraphs.items():
        group.append((pid, node))
        if node.xpath('./w:pPr/w:sectPr', namespaces=NS): groups.append(group); group = []
    if group: groups.append(group)
    questions = [q for section in structure['sections'] for q in section['questions']]
    entries = {entry['paragraph_id']: entry for entry in proposal['bindings']}
    result = {}
    for group in groups:
        labels = []
        for index, (pid, node) in enumerate(group):
            label = label_candidate(''.join(node.xpath('.//w:t/text()', namespaces=NS)))['printed_label']
            if label and label.isdigit(): labels.append((index, pid, label))
        counts = Counter(label for _, _, label in labels)
        for index, (pid, node) in enumerate(group):
            entry = entries.get(pid, {})
            if entry.get('action') != 'replace' or None not in entry.get('selectors', []): continue
            preceding = [value for value in labels if value[0] < index]
            following = [value for value in labels if value[0] > index]
            if not preceding or not following: continue
            before, after = preceding[-1], following[0]
            if counts[before[2]] != 1 or int(after[2]) != int(before[2]) + 1: continue
            matches = [q for q in questions if re.sub(r'[.、．\s]', '', q['number_label']) == before[2]
                and q.get('kind') in {'single_choice', 'multiple_choice'}]
            if len(matches) != 1: continue
            owner = matches[0]['id']
            anchor = entries.get(before[1], {})
            if not any(isinstance(s, str) and s.startswith(owner + '/') for s in anchor.get('selectors', [])): continue
            allowed = {}
            for part_index, (nodes, selector) in enumerate(zip(parts(node), entry['selectors'])):
                if selector is not None: continue
                text = ''.join(n.text or '' for n in nodes)
                letters = [match[1] for match in LABEL.finditer(text)]
                if not 2 <= len(letters) <= 4: continue
                composite = [f'{owner}/option/{letter}/0' for letter in letters]
                source_option_layout(text, composite)
                allowed[str(part_index)] = composite
            if allowed:
                result[pid] = {'owner': owner, 'parts': allowed,
                    'preceding_question_paragraph': before[1], 'next_question_paragraph': after[1]}
    return result


def preflight_composites(bindings, scope):
    result = deepcopy(bindings)
    for entry in result:
        fact = scope.get(entry['paragraph_id'])
        if fact:
            for index, value in fact['parts'].items(): entry['selectors'][int(index)] = value
    return result


def validate_composite_delta(before, after, scope):
    for old, new in zip(before['bindings'], after['bindings']):
        fact = scope.get(old['paragraph_id'])
        if not fact: continue
        if len(old['selectors']) != len(new['selectors']): raise ValueError('复合绑定不得改变文本容器数')
        for index, expected in fact['parts'].items():
            index = int(index)
            if new['selectors'][index] != expected: raise ValueError('复合绑定必须消费明确有序原选项')
            new['selectors'][index] = old['selectors'][index]
