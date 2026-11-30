"""Admission and public progress for one independent regional search round."""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from services.api.settings import settings
from services.curriculum.search_context import validate_search_context, validate_search_purpose
from services.regions import validate_region
from .job_repository import SearchLeaseBusy, TemplateSearchJobRepository
from .repository import TemplateRepository
from .records import TemplateRecords

SEARCH_LIMIT, READ_LIMIT, CANDIDATE_LIMIT, DEADLINE_SECONDS = 4, 10, 3, 180


class SearchNotReady(RuntimeError):
    pass


class SearchRequestConflict(RuntimeError):
    pass


class TemplateSearchJobService:
    def __init__(self, jobs: TemplateSearchJobRepository | None = None,
                 templates: TemplateRepository | None = None, runtime=None):
        self.jobs = jobs or TemplateSearchJobRepository()
        self.templates = templates or TemplateRepository(jobs=self.jobs.jobs)
        self.records = TemplateRecords(self.templates)
        if runtime is None:
            from .hermes_runtime import HermesTemplateSearchRuntime
            runtime = HermesTemplateSearchRuntime()
        self.runtime = runtime

    def start(self, request_key: str, request: dict[str, Any]) -> dict[str, Any]:
        from .policy import require_search_enabled
        require_search_enabled()
        context = copy.deepcopy(request)
        context["target_region"] = validate_region(context["target_region"])
        context["curriculum"] = validate_search_context(context["curriculum"])
        context["purpose"] = validate_search_purpose(context["purpose"])
        request_hash = hashlib.sha256(json.dumps(context, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        prior = self.jobs.find_by_request_key(request_key)
        if prior:
            if prior.get("request_hash") != request_hash:
                raise SearchRequestConflict("同一 Idempotency-Key 不能复用于不同检索条件")
            return self.public(prior)
        provider = settings.template_search_provider
        if provider != "deepseek_anthropic":
            raise SearchNotReady("当前只启用了经核验的 DeepSeek Anthropic 搜索提供商")
        self._assert_ready()
        now = datetime.now(timezone.utc)
        job_id = str(uuid4())
        job = {"job_id": job_id, "exam_id": f"template-search:{job_id}", "job_kind": "template_search",
            "request_key": request_key, "request_hash": request_hash, "status": "QUEUED", "version": 1,
            "created_at": now.isoformat(), "updated_at": now.isoformat(),
            "deadline_utc": (now + timedelta(seconds=DEADLINE_SECONDS)).isoformat(),
            "provider": provider, "search_model_id": settings.deepseek_search_model_id,
            "search_context": context, "activity": [], "usage": {}, "usage_status": "unknown",
            "stop_requested": False}
        stored = self.jobs.admit(job)
        if stored.get("request_hash") != request_hash:
            raise SearchRequestConflict("同一 Idempotency-Key 不能复用于不同检索条件")
        return self.public(stored)

    def get(self, job_id: str) -> dict[str, Any] | None:
        job = self.jobs.get(job_id)
        return self.public(job) if job else None

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        job = self.jobs.cancel(job_id)
        if not job:
            return None
        run_id = job.get("hermes_run_id")
        if run_id:
            self.runtime.stop_job(job_id, run_id)
        return self.public(job)

    def public(self, job: dict[str, Any] | None) -> dict[str, Any] | None:
        if not job:
            return None
        counts = self.jobs.counts(job["job_id"])
        candidates = [self.records.public(item) for item in self.templates.search_candidates(job["job_id"], CANDIDATE_LIMIT)]
        calls = self.jobs.calls(job["job_id"])
        return {"job_id": job["job_id"], "status": job["status"], "version": job["version"],
            "created_at": job["created_at"], "updated_at": job["updated_at"],
            "provider": job["provider"], "request": copy.deepcopy(job["search_context"]),
            "progress": {"searches_used": counts["searches"], "search_limit": SEARCH_LIMIT,
                "reads_used": counts["reads"], "read_limit": READ_LIMIT,
                "candidate_count": len(candidates), "candidate_limit": CANDIDATE_LIMIT},
            "candidates": candidates, "tool_calls": calls,
            "activity": copy.deepcopy(job.get("activity", [])), "error": job.get("error"),
            "error_code": job.get("error_code"), "hermes_status": job.get("hermes_status"),
            "hermes_reconciled_status": job.get("hermes_reconciled_status"),
            "usage": copy.deepcopy(job.get("usage", {})), "usage_status": job.get("usage_status", "unknown")}

    def _assert_ready(self) -> None:
        if settings.template_search_provider != "deepseek_anthropic":
            raise SearchNotReady("检索提供商尚未配置")
        try:
            self.runtime.require_isolated_profile()
        except Exception as exc:
            raise SearchNotReady("独立模板检索 Hermes profile 尚未就绪") from exc
