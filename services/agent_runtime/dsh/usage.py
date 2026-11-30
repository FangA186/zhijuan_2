"""Normalize dsh token usage (camelCase events) to the ledger's snake_case fields.

The real `assistant/message` event carries
`{"inputTokens", "outputTokens", "cacheReadTokens", "cacheWriteTokens", "totalTokens"}`;
the budget receipt only trusts `prompt_tokens`/`completion_tokens`/`total_tokens`.
"""
from __future__ import annotations

_FIELDS = {
    "prompt_tokens": ("prompt_tokens", "inputTokens", "input_tokens"),
    "completion_tokens": ("completion_tokens", "outputTokens", "output_tokens"),
    "total_tokens": ("total_tokens", "totalTokens"),
}


def normalize_usage(source) -> dict:
    if not isinstance(source, dict):
        return {}
    out: dict[str, int] = {}
    for target, keys in _FIELDS.items():
        for key in keys:
            value = source.get(key)
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                out[target] = value
                break
    for key in ("cacheReadTokens", "cacheWriteTokens", "cache_read_tokens", "cache_write_tokens"):
        if isinstance(source.get(key), int) and not isinstance(source.get(key), bool):
            out[key] = source[key]
    # dsh's totalTokens includes cached input; the ledger invariant is prompt + completion == total,
    # so roll cache tokens into prompt_tokens.
    prompt = out.get("prompt_tokens")
    completion = out.get("completion_tokens")
    if prompt is not None:
        prompt += sum(out.get(key, 0) for key in ("cacheReadTokens", "cacheWriteTokens"))
        out["prompt_tokens"] = prompt
    if prompt is not None and completion is not None:
        out["total_tokens"] = prompt + completion
    return out if out.get("total_tokens") is not None or out.get("prompt_tokens") is not None else {}

class UsageAccumulator:
    """Each assistant message is one billed step, not a whole-turn total."""
    def __init__(self):
        self.total = {}
        self.seen = set()
        self.has_steps = False

    def add(self, event):
        data = event.get('data')
        data = data if isinstance(data, dict) else {}
        reason = data.get('reason')
        reason = reason if isinstance(reason, dict) else {}
        usage = next((value for source in (event.get('usage'), data.get('usage'), reason.get('usage'))
                      if (value := normalize_usage(source))), {})
        if not usage:
            return dict(self.total)
        if event.get('type') == 'assistant/message':
            message = data.get('message') or {}
            identity = event.get('seq', message.get('id'))
            if identity is not None and identity in self.seen:
                return dict(self.total)
            if identity is not None:
                self.seen.add(identity)
            if not self.has_steps:
                self.total = {}
            self.has_steps = True
            for key, value in usage.items():
                self.total[key] = self.total.get(key, 0) + value
        elif not self.has_steps:
            self.total = usage
        return dict(self.total)
