"""Shared answer-page boundary rules for legacy and template-search parsing."""
import re

ANSWER_HEADER_REGEX = re.compile(
    r"^\s*[【\[]?(?:参考答案|答案及解析|答案与解析|试题解析|参考答案及评分标准|参考答案与评分标准|答案解析部分|答案|解析|答题卡)[】\]]?[:：\s]*$"
)
_ANSWER_ONLY_TITLE = re.compile(
    r"^\s*(?P<prefix>[\u3400-\u9fffA-Za-z0-9\s（）()\[\]【】·\-—]{2,80}?)\s*"
    r"(?:参考答案(?:(?:及|与)(?:解析|评分标准))?|答案(?:(?:及|与)解析|解析部分|解析)?)\s*$"
)
_TITLE_CONTEXT = re.compile(
    r"(?:省|市|自治区|自治州|地区|盟|州|县|区|20\d{2}(?:年|学年|学年度|届)?|"
    r"小学|初中|高中|高[一二三]|初[一二三]|[一二三四五六七八九1-9]年级|中考|高考)"
)
_TITLE_SUBJECT = re.compile(
    r"(?:语文|数学|英语|物理|化学|生物|历史|地理|思想政治|政治|道德与法治|"
    r"科学|信息技术|通用技术|音乐|美术|体育)"
)
_TITLE_PROSE = re.compile(r"(?:请|结合|根据|回答|说明|解释|分析|作答|考生|本题|本卷|材料|下列)")
_ATTACHED_ANSWER_NOTE = re.compile(r"(?:含|附|及|包含|附有)\s*(?:参考)?答案")


def is_answer_boundary(paragraph: str, index: int) -> bool:
    """Match a standalone section heading or a context-bearing answer-only title."""
    line = paragraph.strip()
    if ANSWER_HEADER_REGEX.fullmatch(line):
        return True
    if index >= 5 or _ATTACHED_ANSWER_NOTE.search(line):
        return False
    match = _ANSWER_ONLY_TITLE.fullmatch(line)
    if not match:
        return False
    prefix = re.sub(r"\s+", "", match.group("prefix"))
    return bool(not _TITLE_PROSE.search(prefix)
                and _TITLE_SUBJECT.search(prefix)
                and (_TITLE_CONTEXT.search(prefix) or _TITLE_SUBJECT.fullmatch(prefix)))
