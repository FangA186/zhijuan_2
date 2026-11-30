"""Expand a structured listening script into an ordered speech/silence/music event list."""
from __future__ import annotations

from services.exam.listening_policy import is_structured_script, section_read_count
from .trial_script import default_trial_conversation, default_trial_opening

MUSIC_SECONDS = 16
LEAD_SILENCE = 1.0
PRE_EXAM_SILENCE = 1.5
DEFAULT_TURN_PAUSE = 0.6
REPEAT_PAUSE = {"sentence": 2.0, "dialogue": 5.0, "passage": 8.0}
DEFAULT_INSTRUCTION_PAUSE = 4.0
DEFAULT_ITEM_PAUSE = {"sentence": 5.0, "dialogue": 8.0, "passage": 12.0}
DEFAULT_SECTION_PAUSE = 2.0
FINAL_SILENCE = 2.0
MAX_EVENTS = 5000
MAX_SECONDS = 3600


class TooManyEvents(ValueError):
    """The assembled audio would exceed the bounded single-file contract."""


def _pause(value, fallback):
    if type(value) in (int, float) and 0 <= value <= 120:
        return float(value)
    return float(fallback)


def _speech(turn, fallback_pause, *, genre=None):
    text = str((turn or {}).get("text") or "").strip()
    if not text:
        return None
    speaker = (turn or {}).get("speaker", "NARRATOR")
    event = {"kind": "speech", "speaker": speaker, "text": text,
             "pause": _pause((turn or {}).get("pause_after"), fallback_pause)}
    if genre:
        event["genre"] = genre
    return event


def _append_speech_with_pause(events, event, *, include_pause=False):
    if not event:
        return
    events.append(event)
    if include_pause and event.get("pause", 0) > 0:
        events.append({"kind": "silence", "seconds": float(event["pause"])})


def _sorted_sections(parts):
    sections = []
    for part in parts or []:
        script = part.get("script") if isinstance(part, dict) else None
        if not is_structured_script(script):
            continue
        part_order = part.get("order") if isinstance(part.get("order"), int) else 0
        for index, section in enumerate(script["sections"]):
            if isinstance(section, dict):
                sections.append((part_order, section.get("order", index + 1), index, section, script))
    sections.sort(key=lambda item: (item[0], item[1], item[2]))
    return sections


def _opening_turns(parts, narration, meta, defaults, include_trial):
    override = (narration or {}).get("opening")
    if override:
        return override
    if include_trial:
        return default_trial_opening(meta)
    for part in parts or []:
        script = part.get("script") if isinstance(part, dict) else None
        if is_structured_script(script) and script.get("opening"):
            return list(script["opening"])
    return defaults["opening"](meta)


def _closing_turns(parts, narration, meta, defaults):
    override = (narration or {}).get("closing")
    if override:
        return override
    for part in parts or []:
        script = part.get("script") if isinstance(part, dict) else None
        if is_structured_script(script) and script.get("closing"):
            return list(script["closing"])
    return defaults["closing"](meta)


def _emit_item_first(events, items, *, genre, base_reads, item_overrides):
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        ov = item_overrides[idx] if idx < len(item_overrides) and isinstance(item_overrides[idx], dict) else {}
        turns = ov.get("turns") or item.get("turns") or []
        reads = ov.get("read_count") or base_reads
        label = str(item.get("label") or "").strip()
        for repeat in range(reads):
            for t_idx, turn in enumerate(turns):
                cur = dict(turn)
                if repeat == 0 and t_idx == 0 and genre == "sentence" and label:
                    text = str(cur.get("text") or "").strip()
                    if text and not text.lower().startswith(label.lower()):
                        prefix = label if label.endswith((".", "。", ":", "：")) else f"{label}."
                        cur["text"] = f"{prefix} {text}"
                event = _speech(cur, 1.0 if genre == "dialogue" else DEFAULT_TURN_PAUSE, genre=genre)
                is_last_turn = t_idx == len(turns) - 1
                _append_speech_with_pause(events, event, include_pause=not is_last_turn)
            gap = _pause(item.get("pause_after"), DEFAULT_ITEM_PAUSE.get(genre, 5.0)) if repeat == reads - 1 else REPEAT_PAUSE.get(genre, 2.0)
            events.append({"kind": "silence", "seconds": gap})


def _emit_section_legacy(events, items, *, genre, base_reads, item_overrides):
    for repeat in range(base_reads):
        if repeat:
            events.append({"kind": "silence", "seconds": DEFAULT_TURN_PAUSE})
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            ov = item_overrides[idx] if idx < len(item_overrides) and isinstance(item_overrides[idx], dict) else {}
            turns = ov.get("turns") or item.get("turns") or []
            label = str(item.get("label") or "").strip()
            if genre in {"sentence", "dialogue"} and label:
                events.append({"kind": "speech", "speaker": "NARRATOR", "text": label, "pause": 0.4})
            for turn in turns:
                event = _speech(turn, DEFAULT_TURN_PAUSE, genre=genre)
                if event:
                    events.append(event)
            events.append({"kind": "silence", "seconds": _pause(
                item.get("pause_after"), DEFAULT_ITEM_PAUSE.get(genre, 5.0))})


def build_events(parts, *, options=None, narration=None, meta=None, read_config=None, defaults):
    """Deterministic event order: opening, trial music (+ optional trial dialog), sections, closing."""
    opts = options or {}
    narration = narration or {}
    include_trial = bool(opts.get("include_trial_dialog"))
    item_first = bool(opts.get("item_first_repeat"))
    events = []
    for turn in _opening_turns(parts, narration, meta, defaults, include_trial):
        _append_speech_with_pause(events, _speech(turn, 1.2), include_pause=include_trial)
    if not include_trial:
        events.append({"kind": "silence", "seconds": LEAD_SILENCE})
    events.append({"kind": "music", "seconds": MUSIC_SECONDS})
    events.append({"kind": "silence", "seconds": PRE_EXAM_SILENCE})
    if include_trial:
        trial_turns = narration.get("trial_dialog") or default_trial_conversation(meta)
        for turn in trial_turns:
            _append_speech_with_pause(events, _speech(turn, 1.0), include_pause=True)
    overrides = narration.get("sections") or {}
    rc_overrides = narration.get("read_counts") or {}
    item_text_overrides = narration.get("item_texts") or {}
    for _part_order, section_order, _index, section, _script in _sorted_sections(parts):
        skey = str(section_order)
        instruction = overrides.get(skey)
        if isinstance(instruction, list):
            for turn in instruction:
                _append_speech_with_pause(events, _speech(turn, DEFAULT_INSTRUCTION_PAUSE), include_pause=item_first)
        else:
            event = _speech(section.get("instruction"), DEFAULT_INSTRUCTION_PAUSE)
            if event:
                event["pause"] = _pause(section.get("instruction", {}).get("pause_after"), DEFAULT_INSTRUCTION_PAUSE)
                _append_speech_with_pause(events, event, include_pause=item_first)
        base_reads = rc_overrides.get(skey) or section_read_count(section, read_config)
        genre = section.get("genre")
        item_ovs = item_text_overrides.get(skey) or []
        if item_first:
            _emit_item_first(events, section.get("items") or [], genre=genre, base_reads=base_reads, item_overrides=item_ovs)
        else:
            _emit_section_legacy(events, section.get("items") or [], genre=genre, base_reads=base_reads, item_overrides=item_ovs)
        events.append({"kind": "silence", "seconds": _pause(section.get("pause_after"), DEFAULT_SECTION_PAUSE)})
    for turn in _closing_turns(parts, narration, meta, defaults):
        events.append(_speech(turn, 2.0))
    events = [e for e in events if e]
    events.append({"kind": "silence", "seconds": FINAL_SILENCE})
    if len(events) > MAX_EVENTS:
        raise TooManyEvents("听力音频片段超过上限")
    total = sum(event.get("seconds", 0) for event in events if event["kind"] != "speech")
    if total > MAX_SECONDS:
        raise TooManyEvents("听力音频静音时长超过上限")
    return events


def speaking_seconds_estimate(events, words_per_second=2.4):
    """Rough duration for the progress display; never used as proof of success."""
    speech = sum(len(event["text"]) for event in events if event["kind"] == "speech")
    return speech / max(words_per_second, 0.1) / 4 + sum(
        event.get("seconds", 0) for event in events if event["kind"] != "speech")
