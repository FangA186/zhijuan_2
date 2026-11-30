"""Block incomplete reference structures without blocking deferred scoring."""
import re


def assert_reference_integrity(structure):
    blocked = []
    for item in (structure or {}).get('unresolved', []):
        field, reason = str(item.get('field','')), str(item.get('reason',''))
        if re.search(r'(?:missing_questions|missing_pages|unreadable|question_count|images)', field, re.I):
            blocked.append(reason or field)
        elif re.search(r'(?:缺失|遗漏|漏读).*(?:题目|试题|第\s*\d+\s*题)|(?:页面|图像).*(?:未读取|未经OCR)', reason):
            blocked.append(reason)
    if blocked:
        raise ValueError('参考卷尚未完整识别，不能据此生成：' + '；'.join(blocked[:4]))
