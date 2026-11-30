"""Durable per-task session-event log for dsh, and terminal derivation for recovery.

The adapter appends every root `session.event` notification to a plain JSONL file
under a stable per-task directory. `get_terminal` replays it without any model
dispatch, so a crashed/unknown task can be reconciled exactly like the legacy
Hermes `/v1/runs/{id}` read. This deliberately does not parse dsh's internal
(zstd) session store: the file we own stays readable and version-stable.
"""
from __future__ import annotations

import json
import os

_STATUS_BY_KIND = {"completed": "completed", "cancelled": "cancelled",
                   "max-tokens": "failed", "error": "failed"}


def append_event(path: str, event: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def read_terminal(path: str, run_id: str) -> dict | None:
    """Return a Hermes-compatible terminal mapping, or None if not yet terminal."""
    if not os.path.isfile(path):
        return None
    text_parts: list[str] = []
    finish: str | None = None
    terminal_error = None
    usage: dict = {}
    from .usage import UsageAccumulator
    meter = UsageAccumulator()
    model = provider = None
    try:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                event = json.loads(line)
                if not isinstance(event, dict):
                    continue
                etype = event.get("type")
                data = event.get("data") or {}
                reason = data.get("reason") if isinstance(data, dict) else None
                reason = reason if isinstance(reason, dict) else {}
                message = data.get("message") if isinstance(data, dict) else None
                message = message if isinstance(message, dict) else {}
                if etype == 'request/header':
                    config = (data.get('header') or {}).get('config') or {}
                    model, provider = config.get('model'), config.get('provider')
                if etype == "assistant/message":
                    for block in message.get("content") or []:
                        if isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
                            text_parts.append(block["text"])
                elif etype == "turn/end":
                    if reason.get("kind"):
                        finish = reason["kind"]
                        from .terminal_failure import terminal_failure_code
                        terminal_error = terminal_failure_code(finish, reason)
                usage = meter.add(event)
    except (OSError, ValueError):
        return None
    if finish is None:
        return None
    status = _STATUS_BY_KIND.get(finish, "failed")
    output = "\n".join(t for t in text_parts if t).strip()
    return {"run_id": run_id, "status": status, "completed": status == "completed", 'model':model, 'provider':provider,
            'engine':'deepseek_harness', 'interrupted': finish == 'cancelled',
            "partial": False, "output": output, "usage": usage,
            "error": "" if status in {"completed", "cancelled"} else terminal_error or f"terminal:{finish}"}


def task_log_path(state_root: str, task_ref: str) -> str:
    import re
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", task_ref)[:120] or "task"
    return os.path.join(state_root, safe, "events.jsonl")
