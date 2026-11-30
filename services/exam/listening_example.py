"""Minimal structured listening example shown to the author model."""
from __future__ import annotations

DEFAULT_READS = {"sentence": 1, "dialogue": 2, "passage": 2}


def read_counts(spec):
    config = (spec or {}).get("listening_config") or {}
    counts = {}
    for genre, fallback in DEFAULT_READS.items():
        value = config.get(f"{genre}_read_count")
        counts[genre] = value if type(value) is int and 1 <= value <= 3 else fallback
    return counts


def listening_example(spec):
    counts = read_counts(spec)
    return {'schema_version': 1,
        'opening': [{'speaker': 'NARRATOR', 'text': '卷头中文旁白'}],
        'sections': [{'order': 1, 'genre': 'dialogue', 'title': '第一节',
            'instruction': {'speaker': 'NARRATOR', 'text': '听对话，选择最佳选项。对话读两遍。'},
            'read_count': counts['dialogue'],
            'items': [{'label': 'Number 1', 'pause_after': 5, 'turns': [
                {'speaker': 'FEMALE', 'text': '英文朗读内容'},
                {'speaker': 'MALE', 'text': '英文朗读内容'}]}]}],
        'closing': [{'speaker': 'NARRATOR', 'text': '听力测试到此结束。'}]}
