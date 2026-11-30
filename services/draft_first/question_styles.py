"""Teacher style allocations with deterministic integer counts, not prompt-only percentages."""
from fractions import Fraction
import re

STYLES = {'scenario': '情景应用', 'inquiry': '探究推理', 'interdisciplinary': '跨学科综合', 'open_response': '开放表达'}
PREFIX = 'question-style:'


def normalize_styles(value=None):
    if value is None:
        value = {'mode': 'exclusive', 'items': []}
    if not isinstance(value, dict) or set(value) - {'mode', 'items'}:
        raise ValueError('题目风格设置格式无效')
    mode, items = value.get('mode', 'exclusive'), value.get('items', [])
    if mode != 'exclusive' or not isinstance(items, list) or len(items) > 8:
        raise ValueError('题目风格分配方式无效')
    seen, labels = set(), set()
    for item in items:
        if (not isinstance(item, dict) or set(item) - {'style','percent','label','description'} or not {'style','percent'} <= set(item)
                or not isinstance(item['style'],str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,39}',item['style']) or item['style']=='ordinary'
                or item['style'] in seen or type(item['percent']) is not int or not 1 <= item['percent'] <= 100):
            raise ValueError('请选择有效风格和1至100的整数占比，风格不能重复')
        if item['style'] not in STYLES and (not isinstance(item.get('label'),str) or not item['label'].strip()):
            raise ValueError('自定义风格需要明确名称')
        if any(not isinstance(item.get(k,''),str) or len(item.get(k,''))>limit for k,limit in [('label',40),('description',300)]):
            raise ValueError('风格名称或说明过长')
        label=(item.get('label') or STYLES.get(item['style'],'')).strip()
        if not label or label in labels:raise ValueError('风格名称不能为空或重复')
        labels.add(label)
        seen.add(item['style'])
    if mode == 'exclusive' and sum(i['percent'] for i in items) > 100:
        raise ValueError('互斥分配的风格占比合计不能超过100%')
    return {'mode': mode, 'items': sorted(items, key=lambda x: list(STYLES).index(x['style']) if x['style'] in STYLES else len(STYLES)+items.index(x))}


def style_targets(preferences, count):
    preferences = normalize_styles(preferences)
    items = preferences['items']
    buckets = [(i['style'], i['percent']) for i in items]
    buckets.append(('ordinary', 100 - sum(i['percent'] for i in items)))
    quotas = {key: Fraction(count * percent, 100) for key, percent in buckets}
    result = {key: int(q) for key, q in quotas.items()}
    remainder = count - sum(result.values())
    ordered = sorted(quotas, key=lambda key: quotas[key] - result[key], reverse=True)
    for key in ordered[:remainder]:
        result[key] += 1
    return {i['style']: result[i['style']] for i in items}


def question_style_report(paper, preferences):
    preferences = normalize_styles(preferences)
    from .answer_tree import answer_nodes
    questions = [n for n, needs in answer_nodes(paper) if needs]
    target = style_targets(preferences, len(questions))
    actual = dict.fromkeys(target, 0)
    question_ids = {n['node_id'] for n in questions}
    for node in paper['nodes']:
        tags = [ref[len(PREFIX):] for ref in node.get('source_refs', []) if ref.startswith(PREFIX)]
        if not tags:
            continue
        if node['node_id'] not in question_ids or len(tags) != len(set(tags)) or set(tags) - set(target):
            raise ValueError('风格标记只能出现在可独立作答小题上，且须使用本次已选风格')
        if preferences['mode'] == 'exclusive' and len(tags) > 1:
            raise ValueError('当前风格为互斥分配，同一小题不能重复计入多个风格')
        for tag in tags:
            actual[tag] += 1
    return {'question_count': len(questions), 'target_counts': target, 'tagged_counts': actual,
            'labels':{i['style']:i.get('label') or STYLES.get(i['style'],i['style']) for i in preferences['items']}, 'semantic_review': 'REVIEW', 'count_matches': actual == target}


def validate_question_styles(paper, preferences):
    if not preferences or not preferences.get('items'):
        return
    report = question_style_report(paper, preferences)
    if not report['count_matches']:
        raise ValueError(f'题目风格数量不符合教师比例：{report}。调整题目及question-style标记，不得只改标记伪装题目风格。')


def public_style_report(paper, preferences):
    if not paper or not preferences or not preferences.get('items'):
        return None
    try:
        return question_style_report(paper, preferences)
    except ValueError as exc:
        return {'semantic_review': 'REVIEW', 'count_matches': False, 'error': str(exc)}
