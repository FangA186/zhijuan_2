"""Temporary local-only raw event view; default off and never part of products."""
import os
from pathlib import Path

_ENV_FILE = Path(__file__).resolve().parents[2] / '.env'


def _flag(name):
    if os.getenv(name) == '1':
        return True
    try:
        return any(line.strip() == name + '=1' for line in _ENV_FILE.read_text(encoding='utf-8').splitlines())
    except OSError:
        return False


def debug_event_fields(job):
    """Return the bounded raw gateway events recorded while the flag was on.

    These records exist only to help the local teacher see what the gateway sent;
    they never reach the specification, student files, checks or exports.
    """
    if not _flag('ZHIJUAN_DEBUG_RAW_EVENTS') or not isinstance(job, dict):
        return {}
    stored = (job.get('feedback') or {}).get('debug_events') or []
    feedback = job.get('feedback') or {}
    events = [item for item in stored if isinstance(item, dict)]
    events += [entry['data'] for entry in (job.get('activity') or [])
               if isinstance(entry, dict) and isinstance(entry.get('data'), dict)
               and entry['data'].get('event') == 'debug.raw']
    text = feedback.get('debug_text')
    fields = {'debug_events': events[-40:]} if events else {}
    if _flag('ZHIJUAN_DEBUG_RAW_TEXT') and isinstance(text, str) and text:
        fields['debug_text'] = text
        fields['debug_text_chars'] = len(text)
    return fields
