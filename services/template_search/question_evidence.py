"""Conservative check for substantive question-body text."""
import re

_ACTIONS = ("计算", "求出", "求", "写出", "说明", "解释", "证明", "分析", "比较", "确定",
    "选择", "判断", "填空", "作图", "回答", "根据", "读图", "解答", "指出", "作文", "阅读")
_LABELS = ("考试须知", "注意事项", "认真审题", "仔细作答", "总分", "满分", "选择题", "填空题",
    "解答题", "阅读理解")


def _english_question(lines: list[str]) -> bool:
    options = set(re.findall(r'(?:^|\s)([A-D])[.、)]\s+\S', '\n'.join(lines)))
    for line in lines:
        stem = re.sub(r'^\s*\d+[.、)]\s*', '', line).strip()
        if re.match(r'^[A-D][.、)]\s', stem):
            continue
        if re.search(r'\b(?:summary|outline|contents|instructions|section|marks?|points?)\b', stem, re.I):
            continue
        words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", stem)
        blank = bool(re.search(r'_{2,}|\(\s*\)', stem))
        simple_subject = bool(re.match(r'^(?:I|you|he|she|it|we|they)\b', stem, re.I))
        if blank and (len(words) >= 3 or (simple_subject and len(words) >= 2)):
            return True
        if len(options) >= 2 and len(words) >= 3:
            return True
        if len(words) >= 5 and re.match(r'^(?:choose|select|complete|fill in|write|explain|describe|translate|answer)\b', stem, re.I):
            return True
    return False


def has_partial_preview_notice(lines: list[str]) -> bool:
    text = re.sub(r'\s+', '', '\n'.join(lines))
    patterns = (
        r'(?:仅|只)(?:展示|显示|提供|预览)(?:前[一二三四五六七八九十\d]+页|部分(?:试题|题目|页面|内容))',
        r'(?:剩余|其余|后续|余下)(?:的)?(?:试题|题目|页面?)[^。！？]{0,60}(?:付费|购买|登录|会员|解锁)',
        r'(?<![无不])(?:需|须|请)(?:要)?(?:付费|购买|登录|成为会员)[^。！？]{0,30}(?:查看|获取|下载)(?:完整|全部|剩余)(?:试卷|试题|题目)',
    )
    return any(re.search(pattern, text) for pattern in patterns)


def has_question_content(lines: list[str]) -> bool:
    text = " ".join(lines)
    text = re.sub(r"第\s*\d+\s*页(?:\s*共\s*\d+\s*页)?|共\s*\d+\s*(?:小题|题|分|页)|每(?:小题|题)\s*\d+(?:\.\d+)?\s*分", "", text)
    for label in _LABELS:
        text = text.replace(label, "")
    if any(word in text for word in _ACTIONS) or any(mark in text for mark in "？?＝=≤≥"):
        return True
    return (len(re.findall(r"[\u3400-\u9fff]", text)) >= 6
            or bool(re.search(r"\d\s*[+\-×÷*/]\s*\d", text)) or _english_question(lines))
