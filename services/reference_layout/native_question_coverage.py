"""Refuse to ship a native paper that silently dropped generated questions.

The native renderer places questions into frozen source slots. When a generated
leaf has no place it can be skipped without an error, producing a paper missing
whole questions. A question counts as placed when any distinctive window of its
sanitised prompt appears in the rendered document.
"""
import re

_WINDOW = 10
_TEXT = re.compile(r"[^0-9A-Za-z\u4e00-\u9fff]+")


def sanitise(text):
    return _TEXT.sub("", text or "")


def _windows(text):
    if len(text) <= _WINDOW:
        return [text] if text else []
    return [text[start:start + _WINDOW] for start in range(0, min(len(text) - _WINDOW + 1, 40), 5)]


def _node_windows(node):
    """Windows must come from single blocks: joining blocks invents false phrases."""
    texts = []
    for block in node.get("prompt") or []:
        if block.get("type") == "text":
            texts.append(block.get("text") or "")
        elif block.get("type") == "table":
            texts.extend(block.get("headers") or [])
            for row in block.get("rows") or []:
                texts.extend(row)
    for option in node.get("options") or []:
        for block in option.get("content") or []:
            if block.get("type") == "text":
                texts.append(block.get("text") or "")
    windows = []
    for text in texts:
        windows.extend(_windows(sanitise(text)))
    return windows


def question_signatures(questions):
    result = []
    for question in questions or []:
        for node in [question, *(question.get("children") or [])]:
            windows = _node_windows(node)
            if windows:
                result.append((node.get("local_id"), windows))
    return result


def missing_questions(questions, document_text):
    compact = sanitise(document_text)
    return [local_id for local_id, windows in question_signatures(questions)
            if not any(window in compact for window in windows)]
