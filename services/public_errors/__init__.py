"""Stable public error contract and safe fallback explanation."""
from .models import PublicError, FieldError, ErrorAction
from .normalize import normalize_error
from .explainer import explain

__all__ = ["PublicError", "FieldError", "ErrorAction", "normalize_error", "explain"]
