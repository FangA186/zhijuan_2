"""Validate teacher facts without silently selecting a different grade or version."""
import re
from fastapi import HTTPException
from services.workbench.guidance_facts import GRADES


def grade_coordinates(grade):
    if grade not in GRADES:
        raise HTTPException(422, '请选择小学、初中或高中有效年级')
    index = GRADES.index(grade)
    return ('primary', index + 1) if index < 6 else ('junior', index - 5) if index < 9 else ('senior', index - 8)


def validate_textbook(supplied, actual):
    if not supplied:
        return
    # Teacher-friendly short names may omit the stage and grade; publisher must agree.
    normalize = lambda text: ''.join(c for c in str(text) if c.isalnum())
    short_name = re.fullmatch(r'([^《]+版)《([^》]+)》', str(supplied))
    matches_short = bool(short_name and all(normalize(part) in normalize(actual) for part in short_name.groups()))
    if normalize(supplied) not in normalize(actual) and not matches_short:
        raise HTTPException(422, '教材名称或版本与可用教材不一致，请核对完整教材名称')


def scope_topics(raw):
    topics = raw.get('topics') if isinstance(raw, dict) else raw
    if isinstance(topics, str):
        topics = [topics] if not isinstance(raw, dict) else None
    if not isinstance(topics, list) or not topics or any(not isinstance(t, str) or not t.strip() for t in topics):
        raise HTTPException(422, '请填写非空考查范围列表')
    return [t.strip() for t in topics]
