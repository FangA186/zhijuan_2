"""Web teacher authentication package (FEAT-AUTH)."""
from .resolver import extract_session_token, resolve_authenticated_teacher
from .security import AuthError, SESSION_COOKIE_NAME, SESSION_TTL_DAYS
from .store import TeacherAuthStore, default_teacher_auth_store

__all__ = [
    "AuthError",
    "SESSION_COOKIE_NAME",
    "SESSION_TTL_DAYS",
    "TeacherAuthStore",
    "default_teacher_auth_store",
    "extract_session_token",
    "resolve_authenticated_teacher",
]
