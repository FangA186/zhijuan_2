"""DeepSeek Harness (dsh) adapter implementing the engine-neutral executor contract.

Each `run_stage` starts an isolated `dsh --profile sdk` subprocess with its own
`DSH_HOME` and workspace, drives one session over newline-delimited JSON-RPC, and
derives the neutral `AgentResult` from `assistant/message` and `turn/end` events.
Cancellation is process termination: the SDK exposes no per-prompt cancel.
"""
from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Mapping

from services.agent_runtime.contract import AgentRequest, AgentResult
from .client import DshJsonRpcClient, DshRuntimeError
from .materials import stage_materials
from .prompt import build_content_blocks
from .layout_tool_output import collect_layout_edits
from .scope import deadline_ts as _deadline_ts, scoped_request as _scoped, ENGINE_VERSION, bundled_version
from .session_log import read_terminal, task_log_path
from .session_tracker import SessionTurnTracker

ENGINE = "deepseek_harness"
ROOT = Path(__file__).resolve().parents[3]


class DshAgentAdapter:
    def __init__(self, *, dsh_bin: str | None = None, base_url: str | None = None,
                 api_key: str | None = None, default_model: str | None = None,
                 reasoning_effort: str | None = None, max_tokens: int | None = None,
                 state_root: str | None = None, materials_root: str | None = None,
                 poll_interval: float = 0.2, tool_policy_role: str | None = None):
        self.tool_policy_role = tool_policy_role
        self.dsh_bin = dsh_bin
        self.engine_version = bundled_version(dsh_bin)
        self.base_url = base_url if base_url is not None else os.getenv("ZHIJUAN_DSH_BASE_URL", "")
        self.api_key = (api_key if api_key is not None
                        else (os.getenv("ZHIJUAN_DSH_API_KEY", "").strip()
                              or os.getenv("DEEPSEEK_API_KEY", "").strip()))
        self.default_model = default_model or os.getenv("ZHIJUAN_DEEPSEEK_MODEL_ID", "deepseek-flash")
        self.reasoning_effort = reasoning_effort
        self.max_tokens = max_tokens
        self.state_root = state_root or os.getenv("ZHIJUAN_DSH_STATE_DIR") or str(ROOT / ".runtime" / "dsh-runs")
        self.materials_root = materials_root or os.getenv("ZHIJUAN_DSH_MATERIALS_ROOT") or str(ROOT / "uploads")
        self.poll_interval = poll_interval
        self._running: dict[str, DshJsonRpcClient] = {}
        self._cancelled: set[str] = set()

    # -- contract ----------------------------------------------------------
    def health(self) -> Mapping[str, Any]:
        from .protocol import health_fields
        return {"agent_framework": ENGINE, "engine_version": self.engine_version, **health_fields(),
                "model_id": self.default_model, "api_configured": bool(self.api_key), "budget_proxy_configured": bool(self.base_url)}

    def capabilities(self) -> Mapping[str, Any]:
        return {"tools_disabled": self.tool_policy_role == "error_explainer", "engine": ENGINE, "native_runs": True, "native_events": True,
                "per_prompt_cancel": False, "session_resume": True, "isolated_subprocess": True,
                "tested_office": False, "tested_vision": False, "tested_usage": False}

    def cancel(self, task_ref: str) -> None:
        self._cancelled.add(task_ref)
        client = self._running.get(task_ref)
        if client is not None:
            client.terminate()

    def get_terminal(self, run_ref: str, timeout: float | None = None) -> Mapping[str, Any] | None:
        """Replay the owned event log; no model dispatch and no dsh internals."""
        return read_terminal(task_log_path(self.state_root, run_ref), run_ref)

    def require_isolated(self, role: str) -> None:
        """dsh isolation is structural: fresh subprocess, DSH_HOME and workspace."""

    def run_stage(self, request: AgentRequest,
                  emit_event: Callable[[Mapping[str, Any]], None] = lambda _: None,
                  cancellation_requested: Callable[[], bool] = lambda: False) -> AgentResult:
        if request.engine != ENGINE:
            return AgentResult("FAILED", None, (), {}, "UNSUPPORTED_ENGINE", ENGINE, self.engine_version, "")
        try:
            if cancellation_requested():
                return AgentResult("CANCELLED", None, (), {}, "TASK_CANCELLED_BEFORE_START", ENGINE, self.engine_version, "")
        except Exception:
            return AgentResult("UNKNOWN", None, (), {}, "DSH_CANCEL_CHECK_UNKNOWN", ENGINE, self.engine_version, "")
        deadline = _deadline_ts(request)
        if deadline < 0:
            return AgentResult("FAILED", None, (), {}, "INVALID_DEADLINE", ENGINE, self.engine_version, "")
        if deadline <= time.time():
            return AgentResult("TIMED_OUT", None, (), {}, "DEADLINE_EXPIRED_BEFORE_ADMISSION", ENGINE, self.engine_version, "")

        scoped = _scoped(request, self.default_model, self.engine_version)
        workspace = tempfile.mkdtemp(prefix="dsh-ws-")
        try:
            materials = stage_materials(workspace, request.material_paths, self.materials_root)
            blocks = build_content_blocks(scoped, tuple(materials))
        except ValueError as exc:
            return AgentResult("FAILED", None, (), {}, f"DSH_INPUT_INVALID:{exc}", ENGINE, self.engine_version, "")

        budget = None
        reserved = False
        if request.budget_group_id:
            from services.requirements.budget import ExamTokenBudget, BudgetUnavailable
            budget = ExamTokenBudget()
            try:
                reserved = budget.reserve(scoped)
            except (BudgetUnavailable, RuntimeError):
                return AgentResult("BUDGET_EXCEEDED", None, (), {}, "EXAM_TOKEN_BUDGET_UNAVAILABLE", ENGINE, self.engine_version, "")

        from .launch import checked_launch
        client = checked_launch(self, request, workspace, budget, reserved)
        if isinstance(client, AgentResult):
            return client
        tracker = SessionTurnTracker(request.task_ref, request.task_ref, emit_event,
                                     log_path=task_log_path(self.state_root, request.task_ref))
        try:
            client.start()
            client.on_notification(tracker.handle)
            client.initialize()
            emit_event({"event": "run_admitted", "task_ref": request.task_ref, "engine": ENGINE,
                        "engine_version": self.engine_version, "session_id": request.task_ref,
                        "deadline_utc": request.deadline_utc})
        except (DshRuntimeError, OSError) as exc:
            client.shutdown()
            return AgentResult("UNKNOWN", None, (), {}, f"DSH_ADMISSION_UNKNOWN:{type(exc).__name__}",
                               ENGINE, self.engine_version, request.task_ref)
        except ValueError:
            client.shutdown()
            return AgentResult('FAILED', None, (), {}, 'DSH_ADMISSION_EVENT_REJECTED_BEFORE_PROMPT',
                               ENGINE, self.engine_version, request.task_ref)

        self._running[request.task_ref] = client
        try:
            client.session_prompt(request.task_ref, blocks)
            result = collect_layout_edits(self._wait(client, tracker, request, emit_event, cancellation_requested, deadline), request, workspace, tracker.tool_calls)
        except DshRuntimeError as exc:
            result = self._interrupted(request, tracker, exc)
        finally:
            self._running.pop(request.task_ref, None)
            from .launch import close_client
            close_client(client, request, emit_event)

        if reserved and budget is not None:
            try:
                budget.settle(request, result)
            except Exception:
                pass
        return result

    def _launch(self, request: AgentRequest, workspace: str) -> DshJsonRpcClient:
        from .launch import launch_client
        return launch_client(self, request, workspace)

    def _interrupted(self, request: AgentRequest, tracker: SessionTurnTracker, exc: DshRuntimeError) -> AgentResult:
        from .launch import interrupted_result
        return interrupted_result(self, request, tracker, exc)

    def _wait(self, client: DshJsonRpcClient, tracker: SessionTurnTracker, request: AgentRequest,
              emit_event: Callable[[Mapping[str, Any]], None],
              cancellation_requested: Callable[[], bool], deadline: float) -> AgentResult:
        from .turn_wait import wait_turn
        wait_turn(client, tracker, request,
                  lambda: request.task_ref in self._cancelled or cancellation_requested(), deadline, self.poll_interval)
        try:
            cancelled = cancellation_requested() or request.task_ref in self._cancelled
        except Exception:
            cancelled = True
        finish = tracker.finish_reason
        if finish is None:
            if cancelled:
                # We terminated the process and no turn terminal was committed.
                return AgentResult("CANCELLED", None, (), tracker.usage, "DSH_CANCELLED",
                                   ENGINE, self.engine_version, request.task_ref)
            return AgentResult("UNKNOWN", None, (), tracker.usage, "DSH_TERMINAL_UNKNOWN",
                               ENGINE, self.engine_version, request.task_ref)
        if cancelled:
            # A terminal arrived after cancellation; never apply a late result.
            return AgentResult("UNKNOWN", None, (), tracker.usage, "DSH_STOP_PENDING",
                               ENGINE, self.engine_version, request.task_ref)
        if finish != "completed":
            from .terminal_failure import resolve_terminal_error
            return AgentResult("FAILED", None, (), tracker.usage,
                               resolve_terminal_error(finish, tracker, client), ENGINE, self.engine_version, request.task_ref)
        state = {"status": "completed", "completed": True, "output": tracker.final_text(),
                 "run_id": request.task_ref, "usage": tracker.usage}
        from services.agent_runtime.validation.final_payload import decode_final_payload
        if request.role in {"material_understanding", "layout_visual_reviewer", "word_layout_editor"}:
            state["output"] = tracker.last_message_text
        payload, error_code = decode_final_payload(request, state)
        try:
            emit_event({"event": "run_completed", "task_ref": request.task_ref, "engine": ENGINE,
                        "engine_version": self.engine_version, "session_id": request.task_ref,
                        "usage": tracker.usage, "finish_reason": finish, "output_valid": error_code is None})
        except Exception:
            return AgentResult("UNKNOWN", payload, (), tracker.usage, "DSH_COMPLETION_EVENT_UNKNOWN",
                               ENGINE, self.engine_version, request.task_ref)
        if error_code:
            return AgentResult("FAILED", payload, (), tracker.usage, error_code,
                               ENGINE, self.engine_version, request.task_ref)
        return AgentResult("SUCCEEDED", payload, (), tracker.usage, None, ENGINE, self.engine_version, request.task_ref)
