"""Safe high-confidence multi-paper prefill from material understanding."""
from services.material_understanding.sources import matches_epoch
from .scope_subset import match_unit_query, row_issue


def _summarize(parent_selection: dict | None, node_ids: list[str]) -> str:
    if not node_ids or not isinstance(parent_selection, dict):
        return ''
    catalogue = parent_selection.get('catalogue') or {}
    books = parent_selection.get('textbooks') or []
    mid = books[0]['material_id'] if books else ''
    titles = []
    for nid in node_ids:
        scoped = f'{len(mid)}:{mid}:{nid}'
        node = catalogue.get(scoped)
        if node and node.get('title'):
            titles.append(node['title'])
    return '、'.join(titles)


def build_prefill_suggestion(session: dict) -> dict | None:
    """Extract high-confidence multi-paper suggestion; never raise or block single-paper flow."""
    try:
        state = session.get('state') or {}
        mu = state.get('material_understanding') or {}
        if mu.get('status') not in {'COMPLETED', 'PARTIAL'}:
            return None
        if not matches_epoch(session, mu.get('input_epoch')):
            return None
        raw = mu.get('multi_paper_suggestion') or (mu.get('payload') or {}).get('multi_paper_suggestion')
        if not isinstance(raw, dict) or raw.get('confidence') != 'high':
            return None
        mode = raw.get('mode')
        raw_rows = raw.get('rows')
        if mode not in {'parallel_ab', 'unit_series'} or not isinstance(raw_rows, list) or len(raw_rows) < 2:
            return None
        parent_selection = state.get('curriculum_selection')
        rows = []
        for idx, item in enumerate(raw_rows):
            if not isinstance(item, dict):
                return None
            title = str(item.get('title') or '').strip()
            if not title or len(title) > 100:
                return None
            overrides = {}
            req = item.get('row_requirements')
            if isinstance(req, str) and req.strip():
                overrides['row_requirements'] = req.strip()[:1000]
            score = item.get('target_total_score_x100')
            if type(score) is int and score > 0:
                overrides['target_total_score_x100'] = score
            scope_ids, issues, summary = [], [], ''
            if mode == 'unit_series':
                matched = match_unit_query(parent_selection, item.get('unit_query'))
                scope_ids = matched['node_ids']
                issues = matched['issues']
                summary = _summarize(parent_selection, scope_ids)
                if not summary and not issues and item.get('unit_query'):
                    summary = str(item['unit_query'])
            elif not isinstance(parent_selection, dict):
                issues = [row_issue('MISSING_SCOPE', 'scope_node_ids', '请核对公共教材范围')]
            rows.append({
                'row_id': None,
                'position': idx,
                'title': title,
                'variant_label': (str(item.get('variant_label')).strip()[:16] if item.get('variant_label') else None),
                'scope_node_ids': scope_ids,
                'scope_summary': summary or ('沿用公共教材范围' if mode == 'parallel_ab' else ''),
                'overrides': overrides,
                'validation_issues': issues,
            })
        return {
            'confidence': 'high',
            'mode': mode,
            'common_requirements': raw.get('common_requirements') if isinstance(raw.get('common_requirements'), str) else None,
            'rows': rows,
        }
    except Exception:
        return None
