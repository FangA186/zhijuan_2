"""Root-session notification tracker for the dsh SDK stream.

Accumulates assistant text, the terminal `turn/end` finish reason, and any usage
pulled from session events; forwards `session.status` transitions as activity.
"""
from __future__ import annotations

from typing import Any, Callable, Mapping


class SessionTurnTracker:
    def __init__(self, session_id: str, task_ref: str, emit: Callable[[Mapping[str, Any]], None],
                 log_path: str | None = None):
        self.session_id = session_id
        self.task_ref = task_ref
        self.emit = emit
        self.log_path = log_path
        self.assistant_text: list[str] = []
        self.last_message_text = ""
        self.tool_calls: list[dict[str, Any]] = []
        self.finish_reason: str | None = None
        self.terminal_error_code: str | None = None
        self.usage: dict[str, Any] = {}
        from .usage import UsageAccumulator
        self._usage_meter = UsageAccumulator()

    def handle(self, method: str, params: Mapping[str, Any]) -> None:
        if method == "session.event" and str(params.get("sessionId")) == self.session_id:
            event = params.get("event") or {}
            self._persist(event)
            data = event.get("data") if isinstance(event.get("data"), dict) else {}
            reason = data.get("reason") if isinstance(data.get("reason"), dict) else {}
            etype = event.get("type")
            if etype == "assistant/message":
                message = data.get("message") if isinstance(data.get("message"), dict) else {}
                self._collect_text(message)
                self._collect_tools(message)
            elif etype == "step/start":
                turn, step = data.get("turn"), data.get("step")
                if type(turn) is int and type(step) is int and 1 <= step <= 100:
                    try:
                        self.emit({"event": "activity", "task_ref": self.task_ref,
                                   "session_id": self.session_id,
                                   "data": {"event": "run.step", "turn": turn, "step": step}})
                    except Exception:
                        pass
            elif etype == "turn/end":
                if reason.get("kind"):
                    self.finish_reason = reason["kind"]
                    if self.finish_reason != 'completed':
                        from .terminal_failure import terminal_failure_code
                        self.terminal_error_code = terminal_failure_code(self.finish_reason, reason)
            from .provider_feedback import retry_activity
            retry = retry_activity(event)
            if retry:
                try:
                    self.emit({'event': 'activity', 'task_ref': self.task_ref,
                               'session_id': self.session_id, 'data': retry})
                except Exception:
                    pass
            self._collect_usage(event)
        elif method == "session.status" and str(params.get("sessionId")) == self.session_id:
            try:
                self.emit({"event": "activity", "task_ref": self.task_ref,
                           "session_id": self.session_id,
                           "data": {"event": "run.status", "status": params.get("status")}})
            except Exception:
                pass

    def _persist(self, event: Mapping[str, Any]) -> None:
        if not self.log_path:
            return
        try:
            from .session_log import append_event
            append_event(self.log_path, dict(event))
        except Exception:
            pass


    def _collect_text(self, message: Mapping[str, Any]) -> None:
        content = message.get("content")
        self.last_message_text = ""
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
                    self.assistant_text.append(block["text"])
                    self.last_message_text += block["text"]
        elif isinstance(content, str):
            self.assistant_text.append(content)
            self.last_message_text = content

    def _collect_tools(self, message: Mapping[str, Any]) -> None:
        content = message.get("content")
        if not isinstance(content, list):
            return
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool-call":
                self.tool_calls.append({"name": str(block.get("name") or "")[:60],
                                        "arguments": block.get("arguments")})

    def _collect_usage(self, event: Mapping[str, Any]) -> None:
        self.usage = self._usage_meter.add(event)

    def final_text(self) -> str:
        return "\n".join(t for t in self.assistant_text if t).strip()
