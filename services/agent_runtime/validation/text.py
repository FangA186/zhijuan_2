"""Shared text helpers: secret redaction and markdown-fence stripping."""
import re


def safe_text(value):
    text = str(value or '')
    text = re.sub(r'(?i)(bearer\s+|(?:api[_-]?key|authorization|password|token)\s*[=:]\s*)[^\s,;"}]+', r'\1[hidden]', text)
    return re.sub(r'\bsk-[A-Za-z0-9_-]+', '[hidden]', text)


def strip_json_fence(value) -> str:
    """Remove a single surrounding ```json ... ``` fence; prose is left untouched.

    Models sometimes wrap the required JSON object in a markdown fence. Stripping
    the fence is formatting normalization only: the remaining text must still be
    valid JSON, so invalid or prose output still fails the same way.
    """
    text = str(value or '').strip()
    if not text.startswith('```'):
        return text
    lines = text.splitlines()
    if lines and lines[0].startswith('```'):
        lines = lines[1:]
    if lines and lines[-1].strip().startswith('```'):
        lines = lines[:-1]
    return '\n'.join(lines).strip()