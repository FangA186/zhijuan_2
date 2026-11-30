"""Apply teacher-entered scores without letting the request alter scoring structure."""
from copy import deepcopy

from .manual_scoring_targets import scoring_limits
from .scoring import apply_scoring_plan, calculate_totals, validate_scoring_plan
from .validation import DraftValidationError, node_map


def unwrap_scoring_plan(proposal):
    if isinstance(proposal, dict):
        return proposal.get('plan', proposal)
    return proposal


def project_scoring_limits(document, plan, source):
    if not document or not isinstance(plan, dict) or not plan.get('items'):
        return None
    if document['revision'] != plan.get('content_revision') or plan.get('status') == 'STALE':
        return None
    try:
        validate_scoring_plan(plan, document)
    except DraftValidationError:
        return {'target_total_score_x100': None, 'sections': [], 'derived_subtotals': {},
                'issues': ['评分方案结构有误，请重新生成']}
    return scoring_limits(document, plan, source)


def _known_points(item):
    return item['points_x100'] if item['status'] == 'KNOWN' else None


def _format_points(points):
    whole, remainder = divmod(points, 100)
    return (f'{whole}.{remainder:02d}'.rstrip('0') if remainder else str(whole)) + '分'


def _check_limit(label, target, current):
    if target is None:
        return f'{label}仍有未定分值' if None in current else None
    known = sum(value for value in current if value is not None)
    if known > target:
        return f'{label}超出目标{_format_points(known - target)}'
    if None in current:
        return f'{label}仍有未定分值'
    if known < target:
        return f'{label}距目标差{_format_points(target - known)}'
    return None


def _validate_limits(document, leaves, limits):
    nodes = node_map(document)
    issues = []
    for index, section in enumerate(limits['sections'], 1):
        chapter = nodes[section['node_id']]
        title = (chapter['text'].splitlines() or [''])[0].strip()[:80] or f'第{index}大题'
        values = [_known_points(leaves[item_id]) for item_id in section['item_ids']]
        if issue := _check_limit(title, section['target_x100'], values):
            issues.append(issue)
    maximum = [_known_points(item) for item in leaves.values() if item['contributes_to_maximum']]
    if issue := _check_limit('整卷', limits['target_total_score_x100'], maximum):
        issues.append(issue)
    if any(_known_points(item) is None for item in leaves.values()):
        issues.append('仍有待定评分项')
    if issues:
        raise DraftValidationError('；'.join(issues))


def apply_manual_scoring(document, plan, current, overrides, source):
    validate_scoring_plan(plan, document)
    if plan['status'] in {'NOT_APPLICABLE', 'STALE'}:
        raise DraftValidationError('当前版本没有可编辑的评分方案')
    limits = scoring_limits(document, plan, source)
    if limits['issues']:
        raise DraftValidationError('；'.join(limits['issues']))
    candidate = deepcopy(plan)
    items = {item['item_id']: item for item in candidate['items']}
    leaves = {key: item for key, item in items.items() if item['kind'] != 'subtotal'}
    for item in leaves.values():
        if item['points_x100'] is not None:
            item['points_x100'] = int(item['points_x100'])
    for key, value in overrides.items():
        if key not in leaves:
            raise DraftValidationError('只能修改当前评分方案的逐题或附加分值')
        if type(value) is not int or value < 0:
            raise DraftValidationError('分值须为非负整数，以百分之一分计')
        leaves[key].update(status='KNOWN', points_x100=value)
    _validate_limits(document, leaves, limits)
    for item_id, children in limits['derived_subtotals'].items():
        items[item_id].update(status='KNOWN', points_x100=sum(leaves[key]['points_x100'] for key in children))
    for section in limits['sections']:
        if item_id := section['subtotal_item_id']:
            items[item_id].update(status='KNOWN', points_x100=section['target_x100'])
    candidate.update(status='PROPOSED', target_total_score_x100=limits['target_total_score_x100'])
    validated = apply_scoring_plan(document, candidate, current)
    if any(value['matches'] is not True for value in calculate_totals(validated)['subtotals'].values()):
        raise DraftValidationError('有评分小计与其关联的逐题合计不一致，请核对评分方案')
    return validated
