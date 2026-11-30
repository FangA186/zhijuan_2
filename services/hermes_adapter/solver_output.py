"""Back-compat shim: moved to `services.agent_runtime.validation.solver_output`."""
from services.agent_runtime.validation.solver_output import (
    MAX_STEP_CHARACTERS, MAX_SUMMARY_CHARACTERS, SOLVER_OUTPUT_INSTRUCTIONS, valid_solver_steps,
)

__all__ = ["MAX_STEP_CHARACTERS", "MAX_SUMMARY_CHARACTERS", "SOLVER_OUTPUT_INSTRUCTIONS", "valid_solver_steps"]