"""Structured teacher listening script for draft-first papers.

The script is teacher-only: it is stored with the content revision, never rendered into
the student paper, and the audio pipeline reads it from the confirmed content.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import jsonschema

from services.exam.listening_policy import (MAX_SCRIPT_TEXT, is_structured_script,
    listening_script_size, listening_script_transcript, section_read_count)

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
_SCHEMA = json.loads((CONTRACTS / "listening-script-v1.schema.json").read_text(encoding="utf-8"))
_PRIVATE = re.compile(r"(?:参考答案|答案|解析|评分标准|评分细则)\s*[:：]", re.IGNORECASE)


class ListeningScriptError(ValueError):
    """The paper's listening transcript is missing, malformed or leaks private content."""


def _label(value):
    return str((value or {}).get("title") or (value or {}).get("source_kind") or "")


def listening_required(structure):
    sections = (structure or {}).get("sections") or []
    for section in sections:
        if not isinstance(section, dict):
            continue
        if "听力" in _label(section):
            return True
        for question in section.get("questions") or []:
            if not isinstance(question, dict):
                continue
            if "听力" in _label(question) or str(question.get("source_kind", "")).startswith("listening_"):
                return True
    return False


def validate_listening(script, *, required):
    if script is None:
        if required:
            raise ListeningScriptError("听力题缺少结构化教师朗读稿")
        return None
    if not is_structured_script(script):
        raise ListeningScriptError("听力朗读稿必须是结构化 ListeningScriptV1")
    try:
        jsonschema.validate(script, _SCHEMA)
    except jsonschema.ValidationError as exc:
        raise ListeningScriptError("听力朗读稿不符合结构化契约") from exc
    size = listening_script_size(script)
    if not 20 <= size <= MAX_SCRIPT_TEXT:
        raise ListeningScriptError("听力朗读稿长度超出允许范围")
    if _PRIVATE.search(listening_script_transcript(script)):
        raise ListeningScriptError("听力朗读稿含答案或评分用语")
    return script


def listening_docx(content, spec, script):
    """Teacher-only Word: opening, per-section instruction, labeled turns, closing."""
    from .docx_helpers import new_document
    validate_listening(script, required=True)
    document = new_document(spec, (content or {}).get("title", "") + "教师听力稿",
                            "教师专用／学生文件不得包含")
    config = (spec or {}).get("listening_config") or {}
    for turn in script.get("opening") or []:
        document.add_paragraph(turn.get("text", ""))
    for section in script.get("sections") or []:
        document.add_heading(f"第{section.get('order')}节 {section.get('title') or ''}".strip(), 1)
        instruction = (section.get("instruction") or {}).get("text", "")
        count = section_read_count(section, config)
        document.add_paragraph(f"【朗读指令】{instruction}（读{count}遍）")
        for item in section.get("items") or []:
            document.add_paragraph(f"{item.get('label') or ''}")
            for turn in item.get("turns") or []:
                label = {"NARRATOR": "旁白", "FEMALE": "女声", "MALE": "男声"}.get(
                    turn.get("speaker"), "旁白")
                document.add_paragraph(f"〔{label}〕{turn.get('text', '')}")
    for turn in script.get("closing") or []:
        document.add_paragraph(turn.get("text", ""))
    return document
