"""Bound mixed-stem image repairs by real OOXML sections and unique printed labels."""
import re
from collections import Counter
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import NS, parts
from services.reference_layout.question_labels import label_candidate
from services.reference_layout.native_selectors import flatten_selectors


def image_stem_scope(source, structure, proposal):
    _, paragraphs = source_tree(source)
    groups, current = [], []
    for pid, node in paragraphs.items():
        current.append((pid, node))
        if node.xpath('./w:pPr/w:sectPr', namespaces=NS): groups.append(current); current = []
    if current: groups.append(current)
    questions = []
    def visit(question):
        questions.append(question)
        for child in question.get('children', []): visit(child)
    for section in structure['sections']:
        for question in section['questions']: visit(question)
    candidates = {}
    bindings = {entry['paragraph_id']: entry for entry in proposal['bindings']}
    for group in groups:
        labels = []
        for index, (pid, node) in enumerate(group):
            text = ''.join(node.xpath('.//w:t/text()', namespaces=NS))
            label = label_candidate(text)
            if label['printed_label'] and label['printed_label'].isdigit():
                labels.append((index, pid, label['printed_label']))
        counts = Counter(label for _, _, label in labels)
        for index, (pid, node) in enumerate(group):
            entry = bindings.get(pid, {})
            rids = node.xpath('.//a:blip/@r:embed', namespaces=NS)
            if entry.get('action') not in {'blank', 'replace'} or not rids or entry.get('images'): continue
            previous = [label for label in labels if label[0] < index]
            following = [label for label in labels if label[0] > index]
            if not previous or not following: raise ValueError('图段缺少同节明确前后题号范围')
            before, after = previous[-1], following[0]
            if counts[before[2]] != 1 or int(after[2]) != int(before[2]) + 1:
                raise ValueError('图段同节题号范围不唯一或不连续')
            matches = [q for q in questions if re.sub(r'[.、．\s]', '', q['number_label']) == before[2]]
            if len(matches) != 1:
                raise ValueError('源题号与结构题号归属不唯一')
            owner = matches[0]['id']
            if entry['action'] == 'blank':
                if owner != entry.get('answer_space_for'):
                    raise ValueError('源题号、结构题号与原空白归属不一致')
            else:
                selectors = flatten_selectors(entry.get('selectors', []))
                if (entry.get('answer_space_for') is not None or not selectors
                        or any(value.partition('/')[0] != owner for value in selectors)):
                    raise ValueError('已有题干绑定与源题号归属不一致')
            kind = {'pinyin_fill': 'pinyin', 'pinyin_word_writing': 'pinyin', 'mind_map_completion': 'mind_map'}.get(matches[0].get('kind'))
            if not kind: raise ValueError('图段原题型不支持局部图语义修复')
            anchor = bindings.get(before[1], {})
            if anchor.get('action') != 'replace' or not any(value and value.startswith(owner + '/')
                    for value in flatten_selectors(anchor.get('selectors', []))):
                raise ValueError('前置题号未绑定同一学生题目')
            texts = [''.join(n.text or '' for n in group) for group in parts(node)]
            candidates[pid] = {'owner': owner, 'diagram_kind': kind, 'relationship_ids': rids,
                'text_part_nonempty': [bool(text.strip()) for text in texts],
                'source_section_start': group[0][0], 'source_section_end': group[-1][0],
                'preceding_question_paragraph': before[1], 'next_question_paragraph': after[1]}
    return candidates


def missing_section_anchor(source, proposal):
    """An omitted section ID is repairable only at a unique retained/excluded boundary."""
    if proposal.get('student_section_id') is not None: return None
    _, paragraphs = source_tree(source)
    ids = list(paragraphs)
    bindings = {entry['paragraph_id']: entry for entry in proposal['bindings']}
    candidates = []
    for index, pid in enumerate(ids):
        if not paragraphs[pid].xpath('./w:pPr/w:sectPr', namespaces=NS): continue
        later = [bindings.get(value) for value in ids[index + 1:]
            if paragraphs[value].xpath('.//w:t|.//a:blip', namespaces=NS)]
        earlier = [bindings.get(value) for value in ids[:index]]
        if (later and all(value and value['action'] == 'exclude' for value in later)
                and any(value and value['action'] == 'replace' for value in earlier)):
            candidates.append(pid)
    if len(candidates) == 1: return candidates[0]
    if candidates: raise ValueError('学生分节锚点不唯一')
    return None
