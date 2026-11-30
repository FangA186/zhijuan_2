"""Reject authoring meta-text that must never print on a student paper."""
import re

PATTERNS = (
    ("PROMPT_LEAK", re.compile(r"命题者提示|命题人提示|命题提示|以下.{0,8}为命题者|给命题者|供命题者")),
    ("ANSWER_LEAK", re.compile(r"参考答案|本题答案|答案要点|评分标准|【解析】|【答案】|解析[:：]")),
    ("MODEL_INSTRUCTION", re.compile(r"以下为.{0,6}拟写|以下材料由.{0,6}编写")),
)


def _texts(public):
    def blocks(items):
        for block in items or []:
            if block.get("type") == "text":
                yield block.get("text") or ""
            elif block.get("type") == "table":
                yield from (block.get("headers") or [])
                for row in block.get("rows") or []:
                    yield from row

    nodes = [public, *(public.get("children") or [])]
    for node in nodes:
        yield from blocks(node.get("prompt"))
        for option in node.get("options") or []:
            yield from blocks(option.get("content"))


def meta_text_hits(public, limit=5):
    """Return up to ``limit`` (code, phrase) hits in student-visible text."""
    hits = []
    for text in _texts(public):
        if not isinstance(text, str) or not text:
            continue
        for code, pattern in PATTERNS:
            match = pattern.search(text)
            if match:
                hits.append((code, match.group(0)))
                if len(hits) >= limit:
                    return hits
    return hits
