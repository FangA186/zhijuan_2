"""Bounded, deduplicated AI explanation with deterministic fallback."""
from concurrent.futures import Future, TimeoutError
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from threading import Lock
from time import monotonic
from typing import Any
from uuid import uuid4

from .models import PublicError

_lock = Lock()
_cache: OrderedDict[str, tuple[float, Future]] = OrderedDict()
_CACHE_TTL = 600.0
_CACHE_LIMIT = 256


def _fallback(error: PublicError, reason: str) -> PublicError:
    error.explanation_source = "fallback"
    # A diagnostic code is safe for logs and helps distinguish unavailable AI.
    return error


def _explain_once(error: PublicError, runner: Any = None) -> PublicError:
    try:
        if runner is None:
            from services.api.settings import settings
            from services.agent_runtime import AgentRequest, get_agent_runner
            runner = get_agent_runner(settings.agent_engine, default_model=settings.deepseek_model_id,
                                      max_tokens=600, tool_policy_role="error_explainer")
        caps = runner.capabilities()
        if caps.get("tools_disabled") is not True:
            return _fallback(error, "TOOL_ISOLATION_UNVERIFIED")
        runner.require_isolated("error_explainer")
        from services.api.settings import settings
        from services.agent_runtime import AgentRequest
        ref = f"public-error-{error.id or uuid4()}"
        request = AgentRequest(task_ref=ref, provider="deepseek-official",
            model_id=settings.deepseek_model_id, role="error_explainer",
            input_payload={"code": error.code, "category": error.category,
                           "title": error.title, "field_errors": [
                               {"field": f.field, "code": f.code} for f in error.field_errors]},
            schema_name="error-explanation-v1", skill_bundle_hash="", policy_hash="",
            max_iterations=1, deadline_utc=(datetime.now(timezone.utc)+timedelta(seconds=8)).isoformat(),
            capability_grant_ref="error-explainer-no-tools")
        result = runner.run_stage(request, lambda _: None, lambda: False)
        payload = result.payload if result.status == "SUCCEEDED" else None
        if not isinstance(payload, dict):
            return _fallback(error, "AI_RUN_FAILED")
        title, message = payload.get("title"), payload.get("message")
        if not isinstance(title, str) or not title.strip() or not isinstance(message, str) or not message.strip():
            return _fallback(error, "AI_OUTPUT_INVALID")
        error.title, error.message = title[:100], message[:500]
        error.explanation_source = "ai"
        return error
    except Exception as exc:
        return _fallback(error, f"AI_UNAVAILABLE_{type(exc).__name__}")


def explain(error: PublicError, *, runner: Any = None) -> PublicError:
    """Explain once per event id; concurrent and repeated calls share its result."""
    key = error.id or str(uuid4())
    now = monotonic()
    with _lock:
        for old_key, (created, old_future) in list(_cache.items()):
            if now - created > _CACHE_TTL and old_future.done():
                _cache.pop(old_key, None)
        cached = _cache.get(key)
        future = cached[1] if cached else None
        owner = future is None
        if owner:
            future = Future()
            _cache[key] = (now, future)
            while len(_cache) > _CACHE_LIMIT:
                oldest_key, (_, oldest_future) = next(iter(_cache.items()))
                if not oldest_future.done():
                    # Keep in-flight deduplication; remove the next completed entry.
                    completed = next((k for k, (_, f) in _cache.items() if f.done()), None)
                    if completed is None:
                        break
                    _cache.pop(completed, None)
                else:
                    _cache.pop(oldest_key, None)
        else:
            _cache.move_to_end(key)
    assert future is not None
    if owner:
        try:
            future.set_result(_explain_once(error, runner))
        except BaseException as exc:
            future.set_result(_fallback(error, f"AI_UNAVAILABLE_{type(exc).__name__}"))
    try:
        return future.result(timeout=8.1)
    except TimeoutError:
        return _fallback(error, "EXPLANATION_DEADLINE")


def clear_cache_for_tests() -> None:
    with _lock:
        _cache.clear()
