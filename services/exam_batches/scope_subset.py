"""Authoritative row-level CurriculumSelection derivation and unit matching."""
import re
from services.curriculum.selection import resolve_selection
from services.workbench.curriculum_selection import validate_saved


def row_issue(code: str, field: str, message: str, *, severity: str = 'blocking',
              candidates: list[dict] | None = None) -> dict:
    return {
        'code': code,
        'severity': severity,
        'field': field,
        'message': message,
        'candidates': list(candidates or []),
    }


def _collect_unit_nodes(units: list[dict], prefix: tuple[str, ...] = ()) -> list[dict]:
    items = []
    for unit in units or []:
        title = str(unit.get('title') or '').strip()
        path = (*prefix, title) if title else prefix
        items.append({
            'node_id': unit.get('node_id'),
            'title': title,
            'path_label': ' / '.join(path),
            'selection': unit.get('selection', 'all'),
            'children': unit.get('children') or [],
        })
        items.extend(_collect_unit_nodes(unit.get('children') or [], path))
    return items


def _selected_leaf_ids(unit: dict) -> list[str]:
    children = unit.get('children') or []
    if not children:
        return [unit['node_id']] if unit.get('node_id') else []
    leaves = []
    for child in children:
        leaves.extend(_selected_leaf_ids(child))
    return leaves


def _summarize_units(derived: dict) -> str:
    books = derived.get('textbooks') or []
    if not books:
        return ''
    titles = [str(u.get('title') or '').strip() for u in books[0].get('selected_units') or [] if u.get('title')]
    return '、'.join(titles)


def _normalize_query(text: str) -> str:
    return re.sub(r'[\s·\-—:：()（）]+', '', str(text or '')).casefold()


def derive_row_selection(parent_selection, scope_node_ids, *, curriculum=None):
    """Derive an immutable row CurriculumSelection constrained to parent_selection."""
    if not isinstance(parent_selection, dict) or not parent_selection.get('textbooks'):
        return None, '', [row_issue('MISSING_SCOPE', 'scope_node_ids', '请先在第一步选择教材与章节范围')]
    repo = curriculum.repo if curriculum is not None else None
    validate_saved(parent_selection, repo)
    if not isinstance(scope_node_ids, list) or not scope_node_ids:
        return None, '', [row_issue('MISSING_SCOPE', 'scope_node_ids', '请为本卷选择至少一个单元或章节')]
    clean_ids = [str(x).strip() for x in scope_node_ids if isinstance(x, str) and x.strip()]
    if len(clean_ids) != len(scope_node_ids) or len(clean_ids) != len(set(clean_ids)):
        return None, '', [row_issue('UNMATCHED_UNIT', 'scope_node_ids', '章节编号格式无效或存在重复项')]
    primary = parent_selection['textbooks'][0]
    request = [{'material_id': primary['material_id'], 'node_ids': clean_ids,
                'catalogue_hash': primary['catalogue_hash']}]
    try:
        derived = resolve_selection(request, repository=repo)
    except ValueError as exc:
        return None, '', [row_issue('UNMATCHED_UNIT', 'scope_node_ids', str(exc))]
    parent_leaves = set(parent_selection.get('allowed_leaf_ids') or [])
    row_leaves = set(derived.get('allowed_leaf_ids') or [])
    if not row_leaves <= parent_leaves:
        return None, '', [row_issue(
            'OUT_OF_PARENT_SCOPE',
            'scope_node_ids',
            '所选章节超出第一步已勾选的教材范围，请调整本卷范围或先扩展第一步教材勾选',
        )]
    return derived, _summarize_units(derived), []


def match_unit_query(parent_selection: dict | None, unit_query: str | None) -> dict:
    """Match a natural-language unit query against selected_units of the primary textbook."""
    query = _normalize_query(unit_query or '')
    if not query or not isinstance(parent_selection, dict) or not parent_selection.get('textbooks'):
        return {'node_ids': [], 'issues': [row_issue('UNMATCHED_UNIT', 'scope_node_ids', '未识别到对应的教材单元，请手动选择')]}
    units = parent_selection['textbooks'][0].get('selected_units') or []
    flat = _collect_unit_nodes(units)
    exact = [u for u in flat if _normalize_query(u['title']) == query]
    matches = exact or [u for u in flat if query in _normalize_query(u['title']) or _normalize_query(u['title']) in query]
    # Deduplicate ancestor/child matches when only one top branch matches cleanly.
    if len(matches) > 1 and exact:
        matches = exact
    if not matches:
        return {'node_ids': [], 'issues': [row_issue(
            'UNMATCHED_UNIT', 'scope_node_ids', f'当前教材目录未匹配到“{unit_query}”，请手动选择单元',
        )]}
    if len(matches) > 1:
        candidates = [{'node_id': m['node_id'], 'title': m['title'], 'path_label': m['path_label']} for m in matches]
        return {'node_ids': [], 'issues': [row_issue(
            'AMBIGUOUS_UNIT', 'scope_node_ids', f'找到多个名称相近的单元“{unit_query}”，请点选确认',
            candidates=candidates,
        )]}
    unit = matches[0]
    node_ids = [unit['node_id']] if unit['selection'] == 'all' else _selected_leaf_ids(unit)
    return {'node_ids': node_ids, 'issues': []}
