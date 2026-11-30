"""Back-compat shim: moved to `services.agent_runtime.validation.schema_validator`."""
from services.agent_runtime.validation.schema_validator import (
    CONTRACTS_DIR, ROOT, SchemaValidationError, load_schema, validate_candidate,
    validate_public_question, validate_student_candidate, validate_template_parse_mapping,
    validate_template_parse_result, validate_template_structure, validate_workbench_command,
)

__all__ = [
    "CONTRACTS_DIR", "ROOT", "SchemaValidationError", "load_schema", "validate_candidate",
    "validate_public_question", "validate_student_candidate", "validate_template_parse_mapping",
    "validate_template_parse_result", "validate_template_structure", "validate_workbench_command",
]