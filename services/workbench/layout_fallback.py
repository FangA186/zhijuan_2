"""Explicit teacher authorization for a clearly labelled reflowed student draft.

The default still refuses to reflow an original layout. With this authorization
the same source template is used, but pagination may differ from the source and
every file carries an explicit review flag.
"""
from datetime import datetime, timezone

from .repository import WorkbenchRepository


def authorize(session_id, version, key):
    if not key or len(key) > 200:
        raise ValueError("缺少幂等键")
    repo = WorkbenchRepository()
    session = repo.get(session_id)
    if not session:
        raise ValueError("工作会话不存在")
    workflow = dict(session.get("state", {}).get("workflow") or {})
    if workflow.get("layout_fallback_authorized"):
        if workflow.get("layout_fallback_key") == key:
            return True
        raise ValueError("已用不同请求授权过版式兜底")
    workflow.update(layout_fallback_authorized=True, layout_fallback_key=key,
                    layout_fallback_authorized_at=datetime.now(timezone.utc).isoformat())
    if repo.save_workflow(session_id, version, workflow) is None:
        raise ValueError("工作会话版本已变化")
    return True


def authorized(session_id):
    if not session_id:
        return False
    session = WorkbenchRepository().get(session_id)
    workflow = ((session or {}).get("state") or {}).get("workflow") or {}
    return workflow.get("layout_fallback_authorized") is True
