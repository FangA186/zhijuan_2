"""Server-only comparison of generated public text with the confirmed source paper."""
import re
import json
import unicodedata


def _normalize(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"[^\w]", "", value, flags=re.UNICODE)


def _block_text(block):
    if block.get("type") == "text":
        return block.get("text", "")
    if block.get("type") == "math":
        return block.get("latex", "")
    if block.get("type") == "asset":
        return block.get("alt", "")
    if block.get("type") in {"table", "diagram"}:
        return json.dumps(block, ensure_ascii=False, sort_keys=True)
    return ""


def _text_blocks(question, *, allow_material_quote=False):
    material_parent = allow_material_quote and question.get("kind") == "material_group"
    blocks = [(_block_text(block), material_parent)
              for block in question.get("prompt", [])]
    blocks += [(_block_text(block), False) for option in question.get("options", [])
               for block in option.get("content", [])]
    for child in question.get("children", []):
        blocks.extend(_text_blocks(child))
    return blocks


def _grams(text):
    return {text[index:index + 4] for index in range(len(text) - 3)}


def _work_title(value):
    text = unicodedata.normalize("NFKC", str(value)).strip()
    match = re.search(r"《([^》]+)》", text)
    return re.sub(r"\s+", "", match.group(1) if match else text)


def check_originality(public, reference_text, slot):
    sources = [_normalize(text) for text in reference_text if isinstance(text, str)]
    sources = [text for text in sources if len(text) >= 8]
    text_contexts = _text_blocks(public, allow_material_quote=True)
    parent_text = "\n".join(raw for raw, parent in text_contexts if parent)
    binding = slot.get("chinese_binding") or {}
    allowed_titles = {_work_title(work) for work in binding.get("allowed_works", []) if isinstance(work, str)}
    parent_titles = {_work_title(title) for title in re.findall(r"《([^》]+)》", parent_text)}
    parent_has_title = bool(allowed_titles & parent_titles)
    blocks = [(raw, _normalize(raw), parent) for raw, parent in text_contexts]
    blocks = [(raw, text, parent) for raw, text, parent in blocks if len(text) >= 8]
    if not sources:
        return "REVIEW", "受信原卷文本为空，需人工复核原创性", "REFERENCE_TEXT_UNAVAILABLE"
    poetry = (slot.get("chinese_binding") or {}).get("kind") == "poetry"
    duplicate = False
    similar = False
    quote = False
    for raw, block, material_parent in blocks:
        block_grams = _grams(block) if len(block) >= 20 else set()
        for source in sources:
            if block == source or (len(block) >= 16 and block in source):
                if _poetry_quote(raw, len(block), poetry, material_parent, parent_has_title):
                    quote = True
                else:
                    duplicate = True
            elif block_grams and len(source) >= 20:
                source_grams = _grams(source)
                shared = len(block_grams & source_grams)
                coverage = shared / max(1, min(len(block_grams), len(source_grams)))
                if shared >= 8 and coverage >= 0.82:
                    if _poetry_quote(raw, len(block), poetry, material_parent, parent_has_title):
                        quote = True
                    else:
                        similar = True
    if duplicate:
        return "FAIL", "新题与已确认参考卷存在重复文本", "REFERENCE_DUPLICATE"
    if similar:
        return "REVIEW", "新题与已确认参考卷文本高度相似，需人工原创性复核", "REFERENCE_SIMILARITY"
    if quote:
        return "REVIEW", "古诗文题槽出现原文引用，已与参考题目复制分开标记，需人工核对题目原创性", "POETRY_QUOTE"
    return "PASS", "未发现与已确认参考卷重复或高相似的题面文本", "REFERENCE_ORIGINALITY"


_QUOTED_REFERENCE = re.compile(r"“[^”]+”|‘[^’]+’|「[^」]+」|『[^』]+』|\"[^\"]+\"|'[^']+'")
_POETRY_TASK_MARKERS = ("请", "结合", "分析", "说明", "概括", "解释", "理由", "题目", "作者")
_POETRY_QUESTION_WORDS = ("怎样", "如何", "为什么", "为何", "何以", "什么", "哪", "谁", "是否", "何时", "何地", "多少")


def _poetry_quote(raw, normalized_length, poetry, material_parent=False, parent_has_title=False):
    if not poetry:
        return False
    citations = list(_QUOTED_REFERENCE.finditer(raw))
    outside = _QUOTED_REFERENCE.sub("", raw)
    if any(marker in raw for marker in _POETRY_QUESTION_WORDS):
        return False
    if any(marker in outside for marker in (*_POETRY_TASK_MARKERS, "?", "？")):
        return False
    if material_parent:
        if any(marker in raw for marker in _POETRY_TASK_MARKERS):
            return False
        return normalized_length <= 120 or parent_has_title
    if normalized_length > 120:
        return False
    if citations:
        return not _normalize(outside)
    return not any(marker in raw for marker in (*_POETRY_TASK_MARKERS, *_POETRY_QUESTION_WORDS, "?", "？"))
