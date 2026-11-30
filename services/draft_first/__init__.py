"""Pure domain services for draft-first paper editing and scoring."""
from .document import (
    RevisionConflict,
    affected_nodes,
    apply_proposal,
    diff_documents,
    restore_revision,
)
from .scoring import (
    apply_scoring_plan,
    calculate_scores,
    calculate_totals,
    validate_scoring_plan,
)
from .validation import (
    DraftValidationError,
    node_hashes,
    public_document,
    schema_validate,
    validate_document,
    validate_paper,
)

__all__ = [
    "DraftValidationError",
    "RevisionConflict",
    "affected_nodes",
    "apply_proposal",
    "apply_scoring_plan",
    "calculate_scores",
    "calculate_totals",
    "diff_documents",
    "node_hashes",
    "public_document",
    "restore_revision",
    "schema_validate",
    "validate_document",
    "validate_paper",
    "validate_scoring_plan",
]
