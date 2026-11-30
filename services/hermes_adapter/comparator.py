"""Back-compat shim: moved to `services.agent_runtime.validation.comparator`."""
from services.agent_runtime.validation.comparator import (
    BlindSolveReport, compare_answers, normalize_text,
)

__all__ = ["BlindSolveReport", "compare_answers", "normalize_text"]