"""Isolated Hermes template parsing; no direct provider or local regex fallback."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Callable

import httpx

from reference_code.adapter_contract import RunRequest, RunResult
from services.api.settings import settings
from services.agent_runtime import get_agent_runner
from services.agent_runtime.validation.final_payload import decode_final_payload
from .parse_mapping import MAX_TEMPLATE_PARSE_INPUT_BYTES

ROOT = Path(__file__).resolve().parents[2]


class TemplateParserRuntime:
    def __init__(self, adapter=None):
        self.adapter = adapter or get_agent_runner(settings.agent_engine,
                                                   default_model=settings.deepseek_model_id)
        self._requests = {}

    def require_isolated_profile(self):
        self.adapter.require_isolated("template_parser")

    def parse_chunk(self, job: dict[str, Any], index: int, segments: list[dict[str, Any]],
                    emit_event: Callable, cancelled: Callable) -> RunResult:
        self.require_isolated_profile()
        skill_path = ROOT / "skills/template-parser/SKILL.md"
        skill = skill_path.read_text(encoding="utf-8")
        source = []
        for item in segments:
            if item.get("context_only"):
                continue
            row = {"source_id": item["source_id"], "kind": item.get("kind", "text")}
            if isinstance(item.get("text"), str):
                row["text"] = item["text"]
            if isinstance(item.get("table_cell"), list) and len(item["table_cell"]) == 3:
                row["table_cell"] = item["table_cell"]
            source.append(row)
        context = [{key: item.get(key) for key in ("source_id", "asset_id", "page", "paragraph_id", "bbox", "text", "kind", "asset_ref")} for item in segments if item.get("context_only")]
        serialized = json.dumps({"template_id": job["template_id"], "source_segments": source,
            "context_only_segments": context}, ensure_ascii=False)
        # Static schema and this shape example are not part of the source-segment budget.
        if len(serialized.encode("utf-8")) > MAX_TEMPLATE_PARSE_INPUT_BYTES:
            raise ValueError("原文过长，暂不能完整解析；原件已保留，请换一份较短的完整参考卷。")
        output_shape = {"schema_version": 1, "template_id": job["template_id"],
            "document_title": "", "duration_minutes": None, "total_score_x100": None,
            "nodes": [], "document_source_ids": [], "answer_sources": [],
            "unclassified_source_ids": []}
        request = RunRequest(task_ref=f"template-parser-{job['job_id']}-{index}", provider="custom:totokens",
            model_id=settings.deepseek_model_id, role="template_parser",
            input_payload={"skill_name": "template-parser", "skill_instructions": skill,
                           "input": {"template_id": job["template_id"], "source_segments": source,
                                    "context_only_segments": context, "output_shape_example": output_shape}},
            schema_name="template_parse_map_v1",
            skill_bundle_hash=hashlib.sha256(skill_path.read_bytes()).hexdigest(), policy_hash="",
            max_iterations=1, deadline_utc=job["deadline_utc"],
            capability_grant_ref="isolated-template-parser-no-tools")
        self._requests[request.task_ref] = request
        result = self.adapter.run_stage(request, emit_event, cancelled)
        return self._attach_budget_receipt(request, result)

    def rebuild_reconcile_request(self, job, index, segments):
        """Rebuild validation context after a worker restart; this never starts a run."""
        skill_path = ROOT / "skills/template-parser/SKILL.md"
        skill = skill_path.read_text(encoding="utf-8")
        source = []
        for item in segments:
            row = {"source_id": item["source_id"], "kind": item.get("kind", "text")}
            if isinstance(item.get("text"), str):
                row["text"] = item["text"]
            if isinstance(item.get("table_cell"), list) and len(item["table_cell"]) == 3:
                row["table_cell"] = item["table_cell"]
            source.append(row)
        context = []
        shape = {"schema_version": 1, "template_id": job["template_id"],
            "document_title": "", "duration_minutes": None, "total_score_x100": None,
            "nodes": [], "document_source_ids": [], "answer_sources": [],
            "unclassified_source_ids": []}
        input_data = {"template_id": job["template_id"], "source_segments": source,
            "context_only_segments": context, "output_shape_example": shape}
        serialized = json.dumps({key: input_data[key] for key in
            ("template_id", "source_segments", "context_only_segments")}, ensure_ascii=False)
        if len(serialized.encode("utf-8")) > MAX_TEMPLATE_PARSE_INPUT_BYTES:
            raise ValueError("原文过长，暂不能完整解析；原件已保留，请换一份较短的完整参考卷。")
        request = RunRequest(task_ref=f"template-parser-{job['job_id']}-{index}", provider="custom:totokens",
            model_id=settings.deepseek_model_id, role="template_parser",
            input_payload={"skill_name": "template-parser", "skill_instructions": skill, "input": input_data},
            schema_name="template_parse_map_v1",
            skill_bundle_hash=hashlib.sha256(skill_path.read_bytes()).hexdigest(), policy_hash="",
            max_iterations=1, deadline_utc=job["deadline_utc"],
            capability_grant_ref="isolated-template-parser-no-tools")
        self._requests[request.task_ref] = request
        return request

    def reconcile_chunk(self, job_id: str, index: int, run_id: str, *, request=None,
                        timeout: float = 5.0, since=None) -> RunResult:
        request = request or self._requests.get(f"template-parser-{job_id}-{index}")
        result = self._reconcile_chunk(job_id, index, run_id, request=request, timeout=timeout)
        return self._attach_budget_receipt(request, result, since=since) if request else result

    def _reconcile_chunk(self, job_id, index, run_id, *, request=None, timeout=5.0):
        request = request or self._requests.get(f"template-parser-{job_id}-{index}")
        if not request or not isinstance(run_id, str) or not run_id.startswith("run_"):
            return RunResult("UNKNOWN", None, (), {}, "HERMES_RECONCILE_NOT_FOUND")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                state = self.adapter.get_terminal(run_id)
            except Exception:
                state = None
            if isinstance(state, dict):
                usage = state.get("usage") if isinstance(state.get("usage"), dict) else {}
                if state.get("status") == "completed" and state.get("completed") is True and not state.get("partial"):
                    payload, error = decode_final_payload(request, state)
                    if error:
                        return RunResult("FAILED", None, (), usage, error)
                    return RunResult("SUCCEEDED", payload, (), usage, None)
                if state.get("status") in {"failed", "cancelled", "interrupted"}:
                    status = "CANCELLED" if state["status"] == "cancelled" else "FAILED" if state["status"] == "failed" else "UNKNOWN"
                    return RunResult(status, None, (), usage, state.get("error_code") or "HERMES_RECONCILED_TERMINAL")
            time.sleep(.25)
        return RunResult("UNKNOWN", None, (), {}, "HERMES_RECONCILIATION_PENDING")

    @staticmethod
    def _attach_budget_receipt(request, result, since=None):
        from services.agent_runtime.validation.budget_receipt import attach_budget_receipt
        return attach_budget_receipt(request, result, settings=settings, http_get=httpx.get, since=since)
