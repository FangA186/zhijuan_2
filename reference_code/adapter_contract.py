"""Back-compat export of the engine-neutral agent contract.

The neutral contract now lives in `services.agent_runtime.contract`. Existing
call sites keep importing `RunRequest` / `RunResult` from this module unchanged;
new call sites should import `AgentRequest` / `AgentResult` / `AgentExecutor`
directly from `services.agent_runtime`. Do not add engine behavior here.
"""
from services.agent_runtime.contract import (
    AgentExecutor,
    AgentRequest,
    AgentResult,
    Engine,
    Role,
)

RunRequest = AgentRequest
RunResult = AgentResult
HermesAdapter = AgentExecutor

__all__ = [
    "AgentExecutor",
    "AgentRequest",
    "AgentResult",
    "Engine",
    "Role",
    "RunRequest",
    "RunResult",
    "HermesAdapter",
]