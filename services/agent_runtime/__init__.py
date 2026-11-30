"""Engine-neutral agent runtime package.

Exposes the DTOs/Protocol (`contract`), the factory (`get_agent_runner`) and the
DeepSeek Harness implementation under `services.agent_runtime.dsh`. See
`docs/decisions/2026-10-28-DSH-migration.md` for the migration decision.
"""
from .contract import AgentExecutor, AgentRequest, AgentResult, Engine, Role
from .factory import get_agent_runner

__all__ = ["AgentExecutor", "AgentRequest", "AgentResult", "Engine", "Role", "get_agent_runner"]