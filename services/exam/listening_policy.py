"""Server-owned listening classification and structured reading-script helpers."""
import json

SPEAKERS = ("NARRATOR", "FEMALE", "MALE")
GENRES = ("sentence", "dialogue", "passage")
DEFAULT_READ_COUNT = {"sentence": 1, "dialogue": 2, "passage": 2}
MAX_SCRIPT_TEXT = 12000


def requires_listening_script(slot):
    if str(slot.get("source_kind", "")).startswith("listening_"):
        return True
    if any(str(child.get("source_kind", "")).startswith("listening_")
           for child in slot.get("child_slots", [])):
        return True
    return "听力" in str(slot.get("section_title", ""))


def is_structured_script(value):
    return (isinstance(value, dict) and value.get("schema_version") == 1
            and isinstance(value.get("sections"), list) and bool(value["sections"]))


def _turn_text(turn):
    return turn.get("text", "") if isinstance(turn, dict) else ""


def listening_script_text(script):
    """Flatten a structured script (or pass through a legacy string) for checks and prompts."""
    if isinstance(script, str):
        return script
    if not is_structured_script(script):
        return ""
    parts = []
    for turn in script.get("opening") or []:
        parts.append(_turn_text(turn))
    for section in script["sections"]:
        if not isinstance(section, dict):
            continue
        parts.append(_turn_text(section.get("instruction")))
        for item in section.get("items") or []:
            if not isinstance(item, dict):
                continue
            for turn in item.get("turns") or []:
                parts.append(_turn_text(turn))
    for turn in script.get("closing") or []:
        parts.append(_turn_text(turn))
    return " ".join(part for part in parts if isinstance(part, str) and part.strip())


def listening_script_size(script):
    return len(listening_script_text(script))


_SPEAKER_LABEL = {"NARRATOR": "旁白", "FEMALE": "女声", "MALE": "男声"}


def listening_script_transcript(script):
    """Labeled transcript for teacher review and blind-solver context; str passthrough."""
    if isinstance(script, str):
        return script
    if not is_structured_script(script):
        return ""
    lines = []
    def add_turn(turn):
        text = _turn_text(turn)
        if text.strip():
            lines.append(f"{_SPEAKER_LABEL.get(turn.get('speaker'), '旁白')}：{text}")
    for turn in script.get("opening") or []:
        add_turn(turn)
    for section in script["sections"]:
        if not isinstance(section, dict):
            continue
        if section.get("title"):
            lines.append(f"【{section['title']}】")
        add_turn(section.get("instruction"))
        for item in section.get("items") or []:
            if isinstance(item, dict) and item.get("label"):
                lines.append(str(item["label"]))
            for turn in (item.get("turns") or [] if isinstance(item, dict) else []):
                add_turn(turn)
    for turn in script.get("closing") or []:
        add_turn(turn)
    return "\n".join(lines)


def section_read_count(section, config=None):
    """Resolve the frozen reading count: teacher config first, then the genre default."""
    genre = section.get("genre") if isinstance(section, dict) else None
    if not isinstance(config, dict):
        config = {}
    key = f"{genre}_read_count" if genre in GENRES else ""
    value = config.get(key)
    return value if type(value) is int and 1 <= value <= 3 else DEFAULT_READ_COUNT.get(genre, 2)


def script_sections(script):
    return script["sections"] if is_structured_script(script) else []


def script_opening(script):
    return list(script.get("opening") or []) if isinstance(script, dict) else []


def script_closing(script):
    return list(script.get("closing") or []) if isinstance(script, dict) else []


def script_leaked_in_public(script, question):
    text = listening_script_text(script)
    normalized = " ".join(text.split()).casefold()
    if len(normalized) < 32:
        return False
    parts = []
    def visit(item):
        for block in item.get("prompt", []):
            if block.get("type") == "text": parts.append(block.get("text", ""))
        for option in item.get("options", []):
            for block in option.get("content", []):
                if block.get("type") == "text": parts.append(block.get("text", ""))
        for child in item.get("children", []): visit(child)
    visit(question)
    visible = " ".join(" ".join(parts).split()).casefold()
    return normalized in visible


def digest(script, config=None):
    """Stable identity for generated scripts; never derived from model prose."""
    payload = {"script": script, "config": config or {}}
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
