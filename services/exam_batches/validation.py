"""Row-level override validation, inheritance resolution and template conflict checks."""
from copy import deepcopy
from services.draft_first.difficulty import normalize_difficulty
from .models import PARALLEL_LOCKED_FIELDS, PARALLEL_OVERRIDABLE_FIELDS, UNIT_OVERRIDABLE_FIELDS
from .scope_subset import derive_row_selection, row_issue

_PURPOSES = {'diagnosis', 'formal', 'practice', 'review'}


def _strict_template_total(session: dict, common_values: dict) -> int | None:
    if common_values.get('reference_question_policy', 'strict') != 'strict':
        return None
    state = session.get('state') or {}
    structure = state.get('structure') or {}
    header = structure.get('header') or {}
    total = header.get('total_score_x100')
    return total if type(total) is int and total > 0 else None


def _normalize_overrides(mode: str, raw_overrides, common_values: dict, template_total: int | None):
    if raw_overrides is None:
        raw_overrides = {}
    if not isinstance(raw_overrides, dict):
        return {}, [row_issue('INVALID_OVERRIDE_VALUE', 'overrides', '单卷覆盖参数格式无效')]
    allowed = PARALLEL_OVERRIDABLE_FIELDS if mode == 'parallel_ab' else UNIT_OVERRIDABLE_FIELDS
    issues, normalized = [], {}
    for key, val in raw_overrides.items():
        if mode == 'parallel_ab' and key in PARALLEL_LOCKED_FIELDS:
            issues.append(row_issue('FORBIDDEN_OVERRIDE', key, f'A/B 平行卷模式下“{key}”须与公共设置一致'))
        elif key not in allowed:
            issues.append(row_issue('INVALID_OVERRIDE_VALUE', key, f'不支持覆盖字段“{key}”'))
        elif val is None:
            continue
        elif key == 'row_requirements':
            if not isinstance(val, str):
                issues.append(row_issue('INVALID_OVERRIDE_VALUE', key, '单卷要求必须为文本'))
            elif len(val.strip()) > 1000:
                issues.append(row_issue('INVALID_OVERRIDE_VALUE', key, '单卷要求不能超过 1000 字'))
            elif val.strip():
                normalized['row_requirements'] = val.strip()
        elif key == 'duration_minutes':
            if type(val) is not int or not 1 <= val <= 1440:
                issues.append(row_issue('INVALID_OVERRIDE_VALUE', key, '单卷考试时长须为 1–1440 的整数'))
            else:
                normalized[key] = val
        elif key == 'purpose':
            if val not in _PURPOSES:
                issues.append(row_issue('INVALID_OVERRIDE_VALUE', key, '单卷考试用途无效'))
            else:
                normalized[key] = val
        elif key == 'target_total_score_x100':
            if type(val) is not int or val <= 0:
                issues.append(row_issue('INVALID_OVERRIDE_VALUE', key, '单卷目标总分须为正整数'))
            else:
                normalized[key] = val
                if template_total is not None and val != template_total:
                    issues.append(row_issue(
                        'TEMPLATE_CONFLICT',
                        'target_total_score_x100',
                        f'参考卷模板总分固定为 {template_total / 100:g} 分，与本卷 {val / 100:g} 分冲突，请调整或恢复继承',
                    ))
    if mode != 'parallel_ab' and ('difficulty_level' in raw_overrides or 'difficulty_distribution' in raw_overrides):
        if raw_overrides.get('difficulty_level') is not None or raw_overrides.get('difficulty_distribution') is not None:
            candidate = {'difficulty_level': raw_overrides.get('difficulty_level', common_values.get('difficulty_level'))}
            if 'difficulty_distribution' in raw_overrides and raw_overrides['difficulty_distribution'] is not None:
                candidate['difficulty_distribution'] = raw_overrides['difficulty_distribution']
            try:
                resolved = normalize_difficulty(candidate)
                normalized['difficulty_level'] = resolved['difficulty_level']
                normalized['difficulty_distribution'] = resolved['difficulty_distribution']
            except ValueError as exc:
                issues.append(row_issue('INVALID_OVERRIDE_VALUE', 'difficulty_level', str(exc)))
    return normalized, issues


def validate_manifest_rows(mode: str, common_values: dict, rows: list[dict],
                           parent_selection: dict | None, session: dict, *, curriculum=None):
    """Validate and resolve all manifest rows without failing draft persistence."""
    template_total = _strict_template_total(session, common_values)
    title_counts = {}
    for row in rows:
        clean_title = str(row.get('title') or '').strip()
        if clean_title:
            title_counts[clean_title] = title_counts.get(clean_title, 0) + 1
    parent_summary = ''
    if parent_selection and parent_selection.get('textbooks'):
        parent_summary = '、'.join(
            str(u.get('title') or '').strip()
            for u in parent_selection['textbooks'][0].get('selected_units') or [] if u.get('title')
        )
    evaluated, blocking_count = [], 0
    for idx, row in enumerate(rows):
        clean_title = str(row.get('title') or '').strip()
        issues = []
        if not clean_title or len(clean_title) > 100:
            issues.append(row_issue('INVALID_OVERRIDE_VALUE', 'title', '卷名须为 1–100 个字符'))
        elif title_counts.get(clean_title, 0) > 1:
            issues.append(row_issue('DUPLICATE_TITLE', 'title', f'同批内卷名“{clean_title}”重复，请区分命名'))
        variant_label = str(row.get('variant_label')).strip() if row.get('variant_label') else None
        group_id = str(row.get('group_id')).strip() if row.get('group_id') else None
        group_mode = row.get('group_mode')
        strict_parallel = mode == 'parallel_ab' and not group_id
        eff_mode = 'parallel_ab' if strict_parallel else (
            'unit_series' if (mode == 'unit_series' or group_mode == 'unit_series') else 'single'
        )
        row_sel = row.get('curriculum_selection') or parent_selection
        scope_ids = list(row.get('scope_node_ids') or [])
        if eff_mode == 'unit_series' or ((mode == 'mixed_groups' or group_id) and scope_ids and row_sel):
            derived, scope_summary, scope_issues = derive_row_selection(
                row_sel, scope_ids, curriculum=curriculum,
            )
            issues.extend(scope_issues)
        else:
            derived = deepcopy(row.get('curriculum_selection')) if row.get('curriculum_selection') else None
            row_books = (row_sel or {}).get('textbooks') or []
            row_sum = '、'.join(str(u.get('title') or '').strip() for u in (row_books[0].get('selected_units') or []) if u.get('title')) if row_books else ''
            scope_summary = row_sum or parent_summary or '沿用公共教材范围'
        override_mode = 'parallel_ab' if strict_parallel else 'unit_series'
        overrides, override_issues = _normalize_overrides(override_mode, row.get('overrides'), common_values, template_total)
        issues.extend(override_issues)
        effective = {**deepcopy(common_values), **deepcopy(overrides)}
        effective['title'] = clean_title
        blocking_count += sum(1 for item in issues if item.get('severity', 'blocking') == 'blocking')
        evaluated.append({
            'row_id': row.get('row_id'),
            'group_id': group_id,
            'group_mode': group_mode,
            'position': idx,
            'title': clean_title,
            'variant_label': variant_label,
            'scope_node_ids': scope_ids,
            'scope_summary': scope_summary,
            'derived_selection': derived,
            'overrides': overrides,
            'effective_values': effective,
            'validation_issues': issues,
        })
    return evaluated, blocking_count
