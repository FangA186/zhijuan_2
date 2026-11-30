"""Allocate and check whole-question difficulty without trusting author labels."""
from collections import defaultdict

LEVELS = ('basic', 'medium', 'advanced')


def difficulty_plan(spec, count=None, reference_slots=None):
    distribution = spec.get('difficulty_distribution')
    if distribution is None:
        return None
    if (not isinstance(distribution, dict) or set(distribution) != set(LEVELS)
            or any(type(value) is not int or not 0 <= value <= 100 for value in distribution.values())
            or sum(distribution.values()) != 100):
        raise ValueError('整卷难度比例无效')
    plan = {'distribution': distribution}
    if count is None:
        return plan
    if type(count) is not int or count < 1:
        raise ValueError('难度比例至少需要一道顶层题')
    shares = [count * distribution[level] for level in LEVELS]
    counts = [share // 100 for share in shares]
    priority = sorted(range(len(LEVELS)), key=lambda i: (-(shares[i] % 100), i))
    for index in priority[:count - sum(counts)]:
        counts[index] += 1
    slots = [{'position': position, 'level': level}
             for position, level in enumerate(
                 (level for level, quantity in zip(LEVELS, counts) for _ in range(quantity)), 1)]
    if reference_slots is not None:
        for slot, refs in zip(slots, reference_slots):
            slot['reference_question_refs'] = refs
    return {**plan, 'counts': dict(zip(LEVELS, counts)), 'slots': slots}


def reference_slots(frozen):
    sections = frozen['spec'].get('content_outline', {}).get('reference_contract', [])
    if not sections:
        return None

    def identifiers(question):
        if question.get('children'):
            for child in question['children']:
                yield from identifiers(child)
        else:
            yield question['id']

    by_section = {s['ref']: s for s in sections}
    slots = []
    for section in frozen['structure']['sections']:
        source = by_section['reference-section:' + section['id']]
        by_id = {q['ref'].split(':', 1)[1]: q['ref'] for q in source['questions']}
        for question in section.get('questions', []):
            refs = [by_id[qid] for qid in identifiers(question) if qid in by_id]
            if refs:
                slots.append(refs)
    if not slots or sorted(ref for slot in slots for ref in slot) != sorted(
        q['ref'] for s in sections for q in s['questions']
    ):
        raise ValueError('参考卷顶层题位无法完整确定')
    return slots


def question_slots(paper):
    children = defaultdict(list)
    for node in paper['nodes']:
        children[node['parent_id']].append(node)

    def walk(parent):
        for node in sorted(children[parent], key=lambda n: n['order']):
            yield node
            if node['kind'] != 'question':
                yield from walk(node['node_id'])

    def descendant_refs(node):
        yield from (ref for ref in node['source_refs']
                    if ref.startswith(('reference-question:', 'planned-question:')))
        for child in children[node['node_id']]:
            yield from descendant_refs(child)

    return [{'node_id': node['node_id'], 'reference_question_refs': list(descendant_refs(node))}
            for node in walk(None) if node['kind'] == 'question']


def resolve_plan(job, paper=None):
    frozen = job['input']
    spec = frozen['spec']
    if spec.get('difficulty_distribution') is None:
        return None
    refs = reference_slots(frozen)
    count = len(refs) if refs else job.get('difficulty_question_count')
    if count is None and paper is not None:
        count = len(question_slots(paper))
    return difficulty_plan(spec, count, refs)


def review_input(job, paper, plan):
    positions = question_slots(paper)
    slots = plan['slots']
    if paper['status'] != 'EDITABLE_DRAFT':
        raise ValueError('完整初稿才能核对难度题位')
    if len(positions) != len(slots):
        raise ValueError(f'顶层题应有 {len(slots)} 道，实际 {len(positions)} 道')
    for position, slot in zip(positions, slots):
        expected = slot.get('reference_question_refs')
        if expected is not None and sorted(expected) != sorted(position['reference_question_refs']):
            raise ValueError(f"第 {slot['position']} 个题位的参考卷题目身份或分组不符")
    spec = job['input']['spec']
    return {'phase': 'difficulty_classification', 'document': paper,
            'curriculum_selection': spec.get('curriculum_selection', {}),
            'generated_diagrams': (job.get('candidate') or {}).get('diagrams', []),
            'top_level_question_ids': [position['node_id'] for position in positions]}


def verify_classifications(review, question_ids, plan):
    if (not isinstance(review, dict) or review.get('status') != 'PASS'
            or review.get('issues') != [] or not isinstance(review.get('difficulty_assessments'), list)):
        raise ValueError('难度复核未形成可用的逐题判断')
    rows = review['difficulty_assessments']
    by_id = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('难度复核题目结构无效')
        node_id = row.get('node_id')
        evidence = row.get('evidence')
        if (node_id not in question_ids or node_id in by_id or row.get('level') not in LEVELS
                or not isinstance(evidence, str) or not evidence.strip()):
            raise ValueError('难度复核含无效、重复或缺证据的题目')
        by_id[node_id] = row
    if set(by_id) != set(question_ids):
        raise ValueError('难度复核未覆盖所有顶层题')
    mismatches = [
        f"第 {slot['position']} 个题位 ({node_id}) 应为 {slot['level']}，复核为 "
        f"{by_id[node_id]['level']}：{by_id[node_id]['evidence']}"
        for node_id, slot in zip(question_ids, plan['slots'])
        if by_id[node_id]['level'] != slot['level']
    ]
    if mismatches:
        raise ValueError('；'.join(mismatches))
    return rows


def assert_difficulty_evidence(job, paper):
    """Keep direct publication callers subject to the same content-bound gate."""
    from services.requirements.catalogue import digest
    plan = resolve_plan(job, paper)
    if not plan:
        return
    evidence = job.get('difficulty_evidence') or {}
    if evidence.get('paper_hash') != digest(paper):
        raise ValueError('当前初稿缺少绑定版本的难度复核')
    review = review_input(job, paper, plan)
    verify_classifications({'status': 'PASS', 'issues': [],
                            'difficulty_assessments': evidence['assessments']},
                           review['top_level_question_ids'], plan)
