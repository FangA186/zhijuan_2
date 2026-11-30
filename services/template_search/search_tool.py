"""Trusted DeepSeek server-search call for the active bounded job."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from services.regions import get_region
from .deepseek_search import SearchProviderError, search
from .job_repository import TemplateSearchJobRepository
from .records import _display_url


def search_bound_job(jobs: TemplateSearchJobRepository, job_id: str, query: str) -> dict[str, Any]:
    from .policy import require_search_enabled
    require_search_enabled()
    if not isinstance(query, str) or not query.strip() or len(query) > 600:
        raise ValueError("search query must be 1–600 characters")
    call_id = str(uuid4())
    jobs.reserve(job_id, call_id, "search", "deepseek_anthropic")
    job = jobs.get(job_id)
    if not job:
        jobs.finish_call(job_id, call_id, "CANCELLED", safe_result={"code": "JOB_UNAVAILABLE"})
        raise ValueError("search job is no longer active")
    if not jobs.tool_dispatch_allowed(job["job_id"], call_id):
        jobs.finish_call(job["job_id"], call_id, "CANCELLED", safe_result={"code": "STOPPED_BEFORE_DISPATCH"})
        raise ValueError("search job stopped before provider dispatch")
    try:
        response = search(_context_query(job, query), model=job["search_model_id"],
            api_key=os.environ.get("DEEPSEEK_API_KEY", ""), timeout=_remaining(job))
    except SearchProviderError as exc:
        safe_events = _safe_events(exc.tool_events)
        jobs.finish_call(job["job_id"], call_id, exc.status, request_id=exc.request_id,
                         usage=exc.usage, safe_result={"code": exc.code, "native_events": safe_events})
        jobs.request_stop(job["job_id"], exc.code)
        raise ValueError("DeepSeek web search failed; this round will not retry") from exc
    except ValueError as exc:
        jobs.finish_call(job["job_id"], call_id, "FAILED", safe_result={"code": "SEARCH_NOT_CONFIGURED"})
        jobs.request_stop(job["job_id"], "SEARCH_NOT_CONFIGURED")
        raise ValueError("DeepSeek web search is not configured") from exc
    except Exception as exc:
        jobs.finish_call(job["job_id"], call_id, "UNKNOWN", safe_result={"code": "SEARCH_TOOL_UNKNOWN"})
        jobs.request_stop(job["job_id"], "SEARCH_TOOL_UNKNOWN")
        raise ValueError("search result is unknown; this round will not retry") from exc
    sources = [{"title": str(item.get("title", ""))[:300], "url": url,
                "page_age": item.get("page_age")} for item in response.results[:10]
               if (url := _display_url(item.get("url")))]
    native_events = _safe_events(response.tool_events)
    jobs.finish_call(job["job_id"], call_id, "SUCCEEDED", request_id=response.request_id,
        usage=response.usage, safe_result={"source_urls": [item["url"] for item in sources],
                                           "native_events": native_events})
    return {"success": True, "results": sources}


def _context_query(job: dict, query: str) -> str:
    context, curriculum = job["search_context"], job["search_context"]["curriculum"]
    region = get_region(context["target_region"]["province_code"], context["target_region"]["city_code"])
    values = [curriculum.get(key) for key in ("textbook_title", "stage", "subject", "grade", "edition", "volume")]
    values += [region["province_name"], region["city_name"], context["purpose"], context.get("prompt"), query]
    return " ".join(str(value).strip() for value in values if value)


def _safe_events(events: list[dict]) -> list[dict]:
    output = []
    for event in events:
        if event.get("type") == "server_tool_use":
            output.append({key: event.get(key) for key in ("type", "id", "name")})
        elif event.get("type") == "web_search_tool_result":
            content = []
            for item in event.get("content", []):
                url = _display_url(item.get("url")) if item.get("type") == "web_search_result" else None
                if url:
                    content.append({"type": "web_search_result", "title": item.get("title", "")[:300], "url": url})
                elif item.get("error_code"):
                    content.append({"type": item.get("type"), "error_code": item["error_code"]})
            output.append({"type": event["type"], "tool_use_id": event.get("tool_use_id"), "content": content})
    return output


def _remaining(job: dict) -> float:
    deadline = datetime.fromisoformat(job["deadline_utc"].replace("Z", "+00:00"))
    remaining = (deadline - datetime.now(timezone.utc)).total_seconds()
    if remaining <= 0:
        raise TimeoutError("search job deadline expired")
    return remaining
