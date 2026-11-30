"""Uncached token budget accounting for bounded AI recovery calls."""
import os


def max_recovery_uncached_tokens():
    """Return configured uncached token limit from env, or None when unset."""
    raw = (os.environ.get('ZHIJUAN_MAX_RECOVERY_UNCACHED_TOKENS') or '').strip()
    try:
        return max(0, int(raw)) if raw else None
    except ValueError:
        return None


def _entry_uncached_tokens(entry):
    if not isinstance(entry, dict):
        return 0
    cached = int(
        entry.get('cacheReadTokens') or entry.get('cache_read_tokens')
        or entry.get('cached_tokens') or entry.get('cached_input_tokens') or 0
    )
    prompt = next((entry[k] for k in ('prompt_tokens', 'input_tokens', 'inputTokens') if entry.get(k) is not None), None)
    comp = next((entry[k] for k in ('completion_tokens', 'output_tokens', 'outputTokens') if entry.get(k) is not None), None)
    if prompt is not None or comp is not None:
        return max(0, int(prompt or 0) - cached) + max(0, int(comp or 0))
    return max(0, int(entry.get('total_tokens') or entry.get('totalTokens') or 0) - cached)


def uncached_tokens_used(usage):
    """Return uncached input+output tokens, subtracting cached prefix reads."""
    if not isinstance(usage, dict):
        return 0
    if any(k in usage for k in ('prompt_tokens', 'input_tokens', 'inputTokens', 'total_tokens', 'totalTokens')):
        return _entry_uncached_tokens(usage)
    return sum(_entry_uncached_tokens(v) for v in usage.values())
