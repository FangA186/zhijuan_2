"""Back-compat shim: moved to `services.agent_runtime.validation.budget_receipt`."""
from services.agent_runtime.validation.budget_receipt import (
    NEVER_DISPATCHED_CODE, PARSER_ROLES, RECEIPT_STATUSES, USAGE_FIELDS, attach_budget_receipt,
)

__all__ = ["NEVER_DISPATCHED_CODE", "PARSER_ROLES", "RECEIPT_STATUSES", "USAGE_FIELDS",
           "attach_budget_receipt"]