"""One Hermes run and one immutable, per-job MCP authorization."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable, Mapping
from uuid import UUID

import httpx

from reference_code.adapter_contract import RunRequest, RunResult
from services.hermes_adapter.http_adapter import HermesHttpAdapter
from . import container_runtime
from .container_lease import load

ROOT = Path(__file__).resolve().parents[2]
_RUN_ID = re.compile(r"^run_[A-Za-z0-9_-]+$")
_SCOPED_TOOLS = {"mcp__zhijuan_search__web_search", "mcp__zhijuan_search__web_read"}


class HermesTemplateSearchRuntime:
    def __init__(self):
        self._transports: dict[str, HermesHttpAdapter] = {}

    def require_isolated_profile(self) -> None:
        container_runtime.check_available()

    def run(self, job: dict[str, Any], emit_event: Callable[[Mapping[str, Any]], None],
            cancellation_requested: Callable[[], bool]) -> RunResult:
        from .policy import require_search_enabled
        require_search_enabled()
        job_id = str(UUID(job["job_id"]))
        lease = container_runtime.start(job_id)
        self._verify_tools(lease)
        transport = HermesHttpAdapter(base_url=lease.hermes_base_url, api_key=lease.api_key)
        self._transports[job_id] = transport
        skill = (ROOT / "skills" / "template-search" / "SKILL.md").read_text(encoding="utf-8")
        request = RunRequest(task_ref=f"template-search-{job_id}", provider="custom:totokens",
            model_id=job["search_model_id"], role="template_search",
            input_payload={"skill_name": "template-search", "skill_instructions": skill,
                           "input": job["search_context"]},
            schema_name="template_search_candidates", skill_bundle_hash="", policy_hash="",
            max_iterations=14, deadline_utc=job["deadline_utc"],
            capability_grant_ref="isolated-local-template-search")
        return transport.run_stage(request, emit_event, cancellation_requested)

    @staticmethod
    def _verify_tools(lease) -> None:
        tools = getattr(lease, "verified_mcp_tools", None)
        builtins = getattr(lease, "verified_builtin_tools", None)
        if set(tools or ()) != _SCOPED_TOOLS or builtins != []:
            raise RuntimeError("检索Hermes只允许两个已绑定任务的MCP工具")

    def stop_job(self, job_id: str, run_id: str) -> None:
        transport = self._transport(job_id)
        if transport and _RUN_ID.fullmatch(run_id):
            try:
                transport._request("POST", f"/v1/runs/{run_id}/stop")
            except httpx.HTTPError:
                pass

    def get_run(self, job_id: str, run_id: str) -> dict[str, Any] | None:
        transport = self._transport(job_id)
        if not transport or not _RUN_ID.fullmatch(run_id):
            return None
        try:
            response = transport._request("GET", f"/v1/runs/{run_id}")
            return response.json() if response.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            return None

    def release(self, job_id: str) -> None:
        lease = load(str(UUID(job_id)))
        if lease:
            lease.release()
        transport = self._transports.pop(job_id, None)
        if transport:
            transport.client.close()

    def _transport(self, job_id: str) -> HermesHttpAdapter | None:
        job_id = str(UUID(job_id))
        if job_id in self._transports:
            return self._transports[job_id]
        lease = load(job_id)
        if not lease:
            return None
        transport = HermesHttpAdapter(base_url=lease.hermes_base_url, api_key=lease.api_key)
        self._transports[job_id] = transport
        return transport
