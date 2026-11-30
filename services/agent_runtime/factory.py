"""Engine-aware agent runner factory.

The active engine is a trusted runtime setting (`ZHIJUAN_AGENT_ENGINE`); the
factory never silently falls back between engines. Until the P4 cutover is
validated the setting defaults to `hermes`, so callers that omit an explicit
engine keep today's behavior; flipping the env variable is the reversible switch.
"""
from __future__ import annotations

from .contract import AgentExecutor, Engine


def get_agent_runner(engine: Engine = "deepseek_harness", *, default_model: str | None = None,
                     timeout: float = 60.0, **kwargs) -> AgentExecutor:
    if engine == "deepseek_harness":
        from .dsh.adapter import DshAgentAdapter
        return DshAgentAdapter(default_model=default_model, **kwargs)
    if engine == "hermes":
        from services.hermes_adapter.adapter import HermesDeepSeekAdapter
        return HermesDeepSeekAdapter(default_model=default_model, timeout=timeout)
    raise ValueError(f"Unsupported agent engine: {engine}")