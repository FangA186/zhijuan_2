"""Ownership and teacher-role enforcement hooks aligned with FEAT-AUTH."""
from fastapi import Request

DEFAULT_TEACHER_OWNER = 'local-teacher'


def current_teacher_owner(request: Request) -> str:
    """Resolve current authenticated teacher subject.

    Until FEAT-AUTH lands, workbench routes sit behind local_teacher loopback
    isolation and default to DEFAULT_TEACHER_OWNER. Tests override this
    FastAPI dependency to verify cross-teacher 403 rejection.
    """
    return getattr(request.state, 'teacher_owner_id', None) or DEFAULT_TEACHER_OWNER


def assert_owner(record_owner: str, current_owner: str) -> None:
    if not record_owner or record_owner != current_owner:
        raise PermissionError('无权访问或修改其他教师的多卷清单')
