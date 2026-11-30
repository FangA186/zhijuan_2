"""Back-compat shim: moved to `services.agent_runtime.validation.blind_runtime`."""
from services.agent_runtime.validation.blind_runtime import BlindSolverRuntime, SecurityIsolationError

__all__ = ["BlindSolverRuntime", "SecurityIsolationError"]