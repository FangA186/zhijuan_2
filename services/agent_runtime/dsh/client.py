"""Thin subprocess JSON-RPC client for the official `dsh --profile sdk` runtime.

Mirrors the wire protocol of the official Python SDK (`deepseek-harness-sdk`):
newline-delimited JSON-RPC 2.0 over stdio. Stdout is protocol-only; diagnostics go
to stderr. One client owns one isolated `DSH_HOME` and one task workspace.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
from typing import Any, Callable

_NOTIFICATION = Callable[[str, dict[str, Any]], None]
_DEFAULT_BIN = "/Applications/DeepSeek Harness.app/Contents/Resources/runtime/cli/bin/dsh"

class DshRuntimeError(RuntimeError):
    """A dsh launch, handshake, or JSON-RPC error raised to the business layer."""


class DshJsonRpcClient:
    def __init__(self, dsh_home: str, *, cwd: str | None = None, dsh_bin: str | None = None,
                 provider: str = "deepseek-official", model: str = "deepseek-flash",
                 reasoning_effort: str | None = None, max_tokens: int | None = None,
                 base_url: str | None = None, api_key: str | None = None):
        self.dsh_home = dsh_home
        self.cwd = cwd or dsh_home
        self.dsh_bin = dsh_bin or os.getenv("ZHIJUAN_DSH_BIN", "").strip() or _DEFAULT_BIN
        self.provider = provider
        self.model = model
        self.reasoning_effort = reasoning_effort
        self.max_tokens = max_tokens
        self.base_url = base_url
        self.api_key = api_key
        self._proc: subprocess.Popen | None = None
        self._pending: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._reader: threading.Thread | None = None
        self._on_notification: _NOTIFICATION = lambda *_: None
        self._closed = False

    # -- lifecycle ---------------------------------------------------------
    def start(self) -> None:
        from .process_policy import command_environment
        command, env = command_environment(self)
        os.makedirs(self.dsh_home, exist_ok=True)
        self._proc = subprocess.Popen(
            command,
            cwd=self.cwd, env=env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, bufsize=1,
        )
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def on_notification(self, handler: _NOTIFICATION) -> None:
        self._on_notification = handler

    def _read_loop(self) -> None:
        assert self._proc and self._proc.stdout
        for line in self._proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                frame = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(frame, dict):
                continue
            rid = frame.get("id")
            method = frame.get("method")
            if rid is not None and isinstance(method, str):
                self._handle_incoming_request(rid, method, frame.get("params") or {})
            elif rid is not None:
                self._resolve(rid, frame)
            elif isinstance(method, str):
                try:
                    self._on_notification(method, frame.get("params") or {})
                except Exception:
                    pass

    def _handle_incoming_request(self, rid: Any, method: str, params: dict) -> None:
        # No SDK client→server request (approval/ask-user) is rendered in this
        # backend; fail closed rather than fabricate an answer.
        self._write({"jsonrpc": "2.0", "id": rid,
                     "error": {"code": -32601, "message": f"unsupported: {method}"}})

    def _resolve(self, rid: Any, frame: dict) -> None:
        with self._lock:
            pending = self._pending.pop(rid, None)
        if pending is None:
            return
        error = frame.get("error")
        if error:
            pending["error"](DshRuntimeError(
                error.get("message", "dsh json-rpc error"), error))
        else:
            pending["ok"](frame.get("result", {}))

    def _write(self, frame: dict) -> None:
        assert self._proc and self._proc.stdin
        self._proc.stdin.write(json.dumps(frame, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()

    def _request(self, method: str, params: dict, timeout: float) -> dict:
        if self._closed or self._proc is None or self._proc.poll() is not None:
            raise DshRuntimeError("dsh runtime is not running")
        rid = f"req_{os.urandom(8).hex()}"
        done: dict[str, Any] = {}
        event = threading.Event()

        def ok(result: dict) -> None:
            done["result"] = result
            event.set()

        def err(exc: BaseException) -> None:
            done["error"] = exc
            event.set()

        with self._lock:
            self._pending[rid] = {"ok": ok, "error": err}
        self._write({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        if not event.wait(timeout):
            with self._lock:
                self._pending.pop(rid, None)
            raise DshRuntimeError(f"dsh {method} timed out")
        if "error" in done:
            raise done["error"]
        return done["result"]

    # -- SDK methods -------------------------------------------------------
    def initialize(self, timeout: float = 30.0) -> dict:
        params: dict[str, Any] = {"cwd": self.cwd, "provider": self.provider, "model": self.model}
        if self.reasoning_effort:
            params["reasoningEffort"] = self.reasoning_effort
        if self.max_tokens:
            params["maxTokens"] = self.max_tokens
        return self._request("initialize", params, timeout)

    def session_prompt(self, session_id: str, content_blocks: list[dict], timeout: float = 30.0) -> dict:
        return self._request("session/prompt", {"sessionId": session_id, "contentBlocks": content_blocks}, timeout)

    def session_resume(self, session_id: str, timeout: float = 30.0) -> dict:
        return self._request("session/resume", {"sessionId": session_id}, timeout)

    def session_wait(self, session_id: str, timeout: float) -> dict:
        return self._request("session/wait", {"sessionId": session_id}, timeout)

    def working_directory_get(self, session_id: str, timeout: float = 30.0) -> dict:
        return self._request("session/working-directory/get", {"sessionId": session_id}, timeout)

    def working_directory_set(self, session_id: str, path: str, timeout: float = 30.0) -> dict:
        return self._request("session/working-directory/set", {"sessionId": session_id, "path": path}, timeout)

    def shutdown(self, timeout: float = 30.0) -> None:
        try:
            self._request("shutdown", {}, timeout)
        except DshRuntimeError:
            pass
        self._closed = True
        self._wait()

    def terminate(self) -> None:
        """Hard cancellation: no per-prompt cancel exists; kill the process tree."""
        self._closed = True
        proc = self._proc
        if proc is None:
            return
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        self._wait()

    def _wait(self) -> None:
        self._reader.join(timeout=2.5)
        proc = self._proc
        if proc is None:
            return
        if proc.poll() is None:
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                pass
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            try:
                if stream is not None:
                    stream.close()
            except OSError:
                pass