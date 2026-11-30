"""Typed visual-review state carried by the layout job and public status."""
STATUSES = ('PENDING', 'RUNNING', 'REVIEW', 'PASS', 'PAUSED', 'BLOCKED', 'UNKNOWN')
USAGE_KEYS = ('prompt_tokens', 'completion_tokens', 'total_tokens', 'runs')


def merge_usage(total, extra):
    result = {key: int((total or {}).get(key) or 0) for key in USAGE_KEYS}
    extra = extra if isinstance(extra, dict) else {}
    for key in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
        result[key] += int(extra.get(key) or 0)
    result['runs'] += int(extra.get('runs') or (1 if extra.get('total_tokens') else 0))
    return result


def normalize_issues(issues, *, source='AI'):
    result = []
    for issue in issues or []:
        if not isinstance(issue, dict):
            raise ValueError('视觉复核问题格式无效')
        page, message = issue.get('page'), issue.get('message')
        if type(page) is not int or page < 1:
            raise ValueError('视觉复核问题页码无效')
        if not isinstance(message, str) or not 1 <= len(message.strip()) <= 600:
            raise ValueError('视觉复核问题说明无效')
        result.append({'page': page, 'message': message.strip(), 'source': source})
    if len(result) > 80:
        raise ValueError('视觉复核问题超过80条，停止展示')
    return result


def build_visual_review(*, status, applied_repair_rounds, issues, candidate_sha256,
                        content_revision, usage, can_continue=False, blocked_reason=None):
    if status not in STATUSES:
        raise ValueError('未知视觉复核状态')
    if type(applied_repair_rounds) is not int or not 0 <= applied_repair_rounds <= 50:
        raise ValueError('修复轮次无效')
    if type(content_revision) is not int or content_revision < 1:
        raise ValueError('内容版本无效')
    if candidate_sha256 is not None and (not isinstance(candidate_sha256, str) or len(candidate_sha256) != 64):
        raise ValueError('候选文件哈希无效')
    reason = blocked_reason.strip() if isinstance(blocked_reason, str) else None
    if reason and len(reason) > 600:
        reason = reason[:600]
    return {'status': status, 'applied_repair_rounds': applied_repair_rounds,
            'issues': normalize_issues(issues), 'candidate_sha256': candidate_sha256,
            'content_revision': content_revision,
            'usage': merge_usage(usage, {}), 'can_continue': bool(can_continue),
            'blocked_reason': reason or None}
