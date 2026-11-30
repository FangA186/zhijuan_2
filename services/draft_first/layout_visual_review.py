"""Execute bounded per-page visual review batches and merge their results."""
from .layout_edit_contract import merge_edits
from .layout_review_inputs import build_payload, build_vision_inputs, review_plans
from .layout_review_state import merge_usage, normalize_issues


def _checked(data, key, expected):
    value = data.get(key)
    if not isinstance(value, list) or len(value) != len(set(value)) or sorted(value) != sorted(expected):
        raise ValueError('视觉复核未完整覆盖本批页码，不能按通过处理')
    return value


def _issues(data, source_count, output_count):
    rows = normalize_issues(data.get('issues'))
    limit = max(source_count, output_count)
    if any(row['page'] > limit for row in rows):
        raise ValueError('视觉复核引用了不存在的页码')
    return rows


def _audit(existing, tool_audit):
    """Keep each batch's native-tool proof as one structured entry."""
    if tool_audit in (None, [], {}):
        return existing
    if isinstance(tool_audit, dict) and tool_audit.get('workspace_confined') is True:
        return [*existing, tool_audit]
    raise ValueError('视觉复核工具审计格式无效')


def _batch(data, plan, source_count, output_count, *, review_only=False):
    if data.get('status') not in {'PASS', 'REVIEW'}:
        raise ValueError('未知视觉复核结论，不能按通过处理')
    _checked(data, 'source_pages_checked', plan['source_pages'])
    _checked(data, 'output_pages_checked', plan['output_pages'])
    issues = _issues(data, source_count, output_count)
    edits = data.get('tool_edits') or []
    if review_only and edits:
        raise ValueError('原卷视觉复核只可报告问题')
    if data.get('status') == 'PASS' and (issues or edits):
        raise ValueError('视觉复核声明PASS却携带问题或修改，拒绝采用')
    if data.get('status') == 'REVIEW' and not issues:
        raise ValueError('视觉复核声明REVIEW却未说明问题，停止复核')
    return issues, edits


def review_layout_pages(dispatch, source_pdf, output_pdf, *, allowed,
                        content_revision, candidate_sha256, repair_rounds,
                        previous_issues, mechanical_issues, material_paths, render_context=None):
    """One review pass over every page. No page is dropped silently."""
    plans, source_count, output_count = review_plans(source_pdf, output_pdf)
    issues, edits, audit, usage = [], [], [], {}
    state = 'PASS'
    for plan in plans:
        images = build_vision_inputs(source_pdf, output_pdf, plan)
        payload = build_payload(plan, source_count, output_count, allowed,
                                content_revision=content_revision,
                                candidate_sha256=candidate_sha256,
                                repair_rounds=repair_rounds,
                                previous_issues=previous_issues,
                                mechanical_issues=mechanical_issues,
                                material_paths=material_paths, render_context=render_context)
        payload['vision_inputs'] = images
        result = dispatch(payload)
        usage = merge_usage(usage, result.usage)
        if result.status in {'UNKNOWN', 'TIMED_OUT'}:
            return {'status': 'UNKNOWN', 'issues': issues, 'edits': [],
                    'usage': usage, 'audit': audit, 'error': result.error_code}
        if result.status != 'SUCCEEDED' or not isinstance(result.payload, dict):
            return {'status': 'FAILED', 'issues': issues, 'edits': [],
                    'usage': usage, 'audit': audit, 'error': result.error_code}
        try:
            batch_issues, batch_edits = _batch(result.payload, plan, source_count, output_count,
                                              review_only=allowed.get('review_only') is True)
            audit = _audit(audit, result.payload.get('tool_audit'))
            edits = merge_edits(edits, batch_edits, replace=False)
        except ValueError as exc:
            return {'status': 'FAILED', 'issues': issues, 'edits': [],
                    'usage': usage, 'audit': audit, 'error': str(exc)}
        issues.extend(batch_issues)
        if result.payload.get('status') == 'REVIEW' or batch_issues:
            state = 'REVIEW'
    return {'status': state, 'issues': normalize_issues(issues), 'edits': edits,
            'usage': usage, 'audit': audit, 'error': None}
