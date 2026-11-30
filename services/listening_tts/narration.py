"""Teacher-editable narration text, per-section read counts, and item text overrides."""
from __future__ import annotations

MAX_TURN_TEXT = 2000
MAX_ITEM_OVERRIDES = 80
TURN_KEYS = {"speaker", "text", "pause_after"}
ITEM_KEYS = {"read_count", "turns"}
SPEAKERS = ("NARRATOR", "FEMALE", "MALE")
NARRATION_KEYS = {"opening", "sections", "closing", "trial_dialog", "read_counts", "item_texts"}

PLACEHOLDER_KEYS = ("title", "grade_label", "subject_label", "exam_name")

DEFAULT_OPENING = (
    "{title}",
    "请听下面一段音乐，并调试音量。",
    "听力测试现在开始。",
)
DEFAULT_TITLE_FALLBACK = "听力测试"
DEFAULT_CLOSING = "听力测试到此结束，请同学们继续完成笔试部分。"


class InvalidNarration(ValueError):
    """Teacher narration override is malformed or too long."""


def _turn(speaker, text, pause_after=None):
    turn = {"speaker": speaker, "text": text}
    if pause_after is not None:
        turn["pause_after"] = pause_after
    return turn


def render_placeholders(text, meta):
    value = str(text or "")
    for key in PLACEHOLDER_KEYS:
        replacement = str((meta or {}).get(key) or "")
        value = value.replace("{" + key + "}", replacement)
    return value.strip()


def default_opening(meta):
    meta = dict(meta or {})
    title = str(meta.get("title") or "").strip() or str(meta.get("exam_name") or "").strip() or DEFAULT_TITLE_FALLBACK
    meta["title"] = title
    return [_turn("NARRATOR", render_placeholders(line, meta), 1.5) for line in DEFAULT_OPENING]


def default_closing(meta=None):
    return [_turn("NARRATOR", DEFAULT_CLOSING, 2.0)]


def _turns(value, label):
    if isinstance(value, str):
        text = value.strip()
        if not text or len(text) > MAX_TURN_TEXT:
            raise InvalidNarration(f"{label}长度无效")
        return [_turn("NARRATOR", text)]
    if not isinstance(value, list) or not value:
        raise InvalidNarration(f"{label}格式无效")
    turns = []
    for raw in value:
        if not isinstance(raw, dict) or set(raw) - TURN_KEYS:
            raise InvalidNarration(f"{label}格式无效")
        speaker, text = raw.get("speaker"), raw.get("text")
        if speaker not in SPEAKERS:
            raise InvalidNarration(f"{label}说话人无效")
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TURN_TEXT:
            raise InvalidNarration(f"{label}文本无效")
        pause = raw.get("pause_after")
        if pause is not None and (type(pause) not in (int, float) or not 0 <= pause <= 120):
            raise InvalidNarration(f"{label}停顿无效")
        turns.append(_turn(speaker, text.strip(), pause))
    return turns


def _normalize_read_count(value, label):
    if type(value) is not int or not 1 <= value <= 5:
        raise InvalidNarration(f"{label}遍数须为 1–5 的整数")
    return value


def _normalize_item_texts(raw_map, allowed):
    if not isinstance(raw_map, dict):
        raise InvalidNarration("题目朗读文本格式无效")
    out = {}
    for key, raw_items in raw_map.items():
        skey = str(key).strip()
        if skey not in allowed:
            raise InvalidNarration("题目朗读文本引用了不存在的大题")
        if not isinstance(raw_items, list) or len(raw_items) > MAX_ITEM_OVERRIDES:
            raise InvalidNarration("题目朗读文本列表格式无效")
        cleaned = []
        for entry in raw_items:
            if entry is None:
                cleaned.append({})
                continue
            if not isinstance(entry, dict) or set(entry) - ITEM_KEYS:
                raise InvalidNarration("单题朗读覆盖包含未知字段")
            item = {}
            if entry.get("read_count") is not None:
                item["read_count"] = _normalize_read_count(entry["read_count"], "单题朗读")
            if entry.get("turns") is not None:
                item["turns"] = _turns(entry["turns"], "单题朗读文本")
            cleaned.append(item)
        if cleaned:
            out[skey] = cleaned
    return out


def normalize_narration(value, section_orders):
    """Only supplied parts override defaults; section keys must match real section orders."""
    if value is None:
        value = {}
    if not isinstance(value, dict) or set(value) - NARRATION_KEYS:
        raise InvalidNarration("提示旁白设置包含未知字段")
    allowed = {str(int(order)) for order in section_orders}
    sections = {}
    raw_sections = value.get("sections") or {}
    if not isinstance(raw_sections, dict):
        raise InvalidNarration("各节引导语格式无效")
    for key, text in raw_sections.items():
        normalized_key = str(key).strip()
        if normalized_key not in allowed:
            raise InvalidNarration("各节引导语引用了不存在的大题")
        sections[normalized_key] = _turns(text, "本节引导语")
    result = {"sections": sections}
    if value.get("opening") is not None:
        result["opening"] = _turns(value["opening"], "卷头提示")
    if value.get("closing") is not None:
        result["closing"] = _turns(value["closing"], "结束语")
    if value.get("trial_dialog") is not None:
        result["trial_dialog"] = _turns(value["trial_dialog"], "试听对话")
    if value.get("read_counts"):
        raw_rc = value["read_counts"]
        if not isinstance(raw_rc, dict):
            raise InvalidNarration("各节朗读遍数格式无效")
        rc_out = {}
        for key, count in raw_rc.items():
            skey = str(key).strip()
            if skey not in allowed:
                raise InvalidNarration("各节朗读遍数引用了不存在的大题")
            rc_out[skey] = _normalize_read_count(count, "各节朗读")
        if rc_out:
            result["read_counts"] = rc_out
    if value.get("item_texts"):
        items_out = _normalize_item_texts(value["item_texts"], allowed)
        if items_out:
            result["item_texts"] = items_out
    return result
