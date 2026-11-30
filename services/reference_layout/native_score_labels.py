"""Restore source-proven printed scores from frozen public question scores."""
import re

SCORE = re.compile(r'([（(])\s*(?:本小题满分\s*)?(\d{1,3}(?:\.\d{1,2})?)\s*分\s*([）)])\s*$')
HEAD = re.compile(r'^\s*\d+\s*[．.、]\s*')
HEAD_SCORE = re.compile(r'([（(])\s*(?:本小题满分\s*)?(\d{1,3}(?:\.\d{1,2})?)\s*分\s*([）)])')


def _score(text):
    prefix = HEAD.match(text)
    start = HEAD_SCORE.match(text[prefix.end():]) if prefix else None
    return (start, prefix.end()) if start else (SCORE.search(text), None)


def question_scores(questions, aliases, structure):
    values = {}
    def visit(question):
        children = question.get('children') or []
        value = sum(visit(child) for child in children) if children else question['score_x100']
        values[question['local_id']] = value
        return value
    for question in questions:
        visit(question)
    result = {}
    def source_score(question):
        children = question.get('children') or []
        owner = question['id']
        if children:
            value = sum(source_score(child) for child in children)
        else:
            target = aliases.get(owner, owner)
            value = values.get(target)
        if value is not None:
            result[owner] = value
        return value or 0
    for section in structure.get('sections', []):
        for question in section['questions']:
            source_score(question)
    return result


def restore_score(source, rendered, owner, scores):
    match, position = _score(source)
    if match is None or owner not in scores:
        return rendered
    from decimal import Decimal
    score = int(Decimal(match[2]) * 100)
    if score != scores[owner]:
        raise ValueError('NATIVE_PRINTED_SCORE_FROZEN_MISMATCH')
    existing, _ = _score(rendered)
    if existing:
        if int(Decimal(existing[2]) * 100) != score:
            raise ValueError('NATIVE_GENERATED_PRINTED_SCORE_MISMATCH')
        return rendered
    if position is not None:
        prefix = HEAD.match(rendered)
        if prefix is None:
            raise ValueError('NATIVE_PRINTED_SCORE_NUMBER_REQUIRED')
        return rendered[:prefix.end()] + match.group(0).strip() + rendered[prefix.end():]
    return rendered.rstrip() + ' ' + match.group(0).strip()
