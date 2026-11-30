from dataclasses import asdict, dataclass, field
from typing import Literal

Category = Literal["validation", "permission", "not_found", "conflict", "rate_limit", "upstream", "internal"]

@dataclass
class FieldError:
    field: str
    code: str
    message: str

@dataclass
class ErrorAction:
    id: str
    label: str
    kind: Literal["retry", "navigate", "edit", "contact", "dismiss"] = "dismiss"

@dataclass
class PublicError:
    id: str
    code: str
    category: Category
    title: str
    message: str
    retryable: bool = False
    trace_id: str = ""
    field_errors: list[FieldError] = field(default_factory=list)
    actions: list[ErrorAction] = field(default_factory=list)
    explanation_source: Literal["ai", "fallback"] = "fallback"
    schema_version: int = 1

    def to_dict(self) -> dict:
        return {"error": asdict(self)}
