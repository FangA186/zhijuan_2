"""Operator approval for one source/session; model roles cannot write this file."""
import json
from pathlib import Path

APPROVALS = Path(__file__).resolve().parents[2] / '.runtime/structure-repair-approvals.json'


def repair_allowed(job, attempt):
    if type(attempt) is not int or attempt < 1:
        return False
    if attempt == 1:
        return True
    try:
        entries = json.loads(APPROVALS.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False
    if not isinstance(entries, list):
        return False
    return any(isinstance(entry, dict) and entry.get('max_attempts') == 'unlimited'
        and bool(entry.get('approval_ref'))
        and all(isinstance(job.get(key), str) and entry.get(key) == job[key]
            for key in ('template_id', 'workbench_session_id', 'source_revision'))
        for entry in entries)


def next_attempt(job):
    previous = job.get('repair_attempt', 0)
    if type(previous) is not int or previous < 0:
        raise ValueError('修复次数记录无效')
    attempt = previous + 1
    if not repair_allowed(job, attempt):
        raise ValueError('修复次数已达到已确认授权上限')
    return attempt
