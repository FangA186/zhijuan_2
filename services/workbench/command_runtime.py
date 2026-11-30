"""Hermes command interpretation. This runtime proposes; server code executes."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from reference_code.adapter_contract import RunRequest, RunResult
from services.api.settings import settings
from services.agent_runtime import get_agent_runner
from services.agent_runtime.validation.final_payload import decode_final_payload

ROOT = Path(__file__).resolve().parents[2]


class WorkbenchCommandRuntime:
    def __init__(self, adapter=None):
        self.adapter = adapter or get_agent_runner(settings.agent_engine,
                                                   default_model=settings.deepseek_model_id)

    def _request(self, job, workbench, user_text):
        path = ROOT / "skills/workbench-command/SKILL.md"
        skill = path.read_text(encoding="utf-8")
        context = {"session_id": workbench["session_id"], "exam_id": workbench["exam_id"],
            "version": workbench["version"], "workflow": workbench.get("workflow"),
            "spec": workbench.get("spec"), "structure": workbench.get("structure"),
            "messages": workbench.get("messages", [])[-12:], "files": workbench.get("files", [])}
        references = job.get('file_references') or []
        if references:
            from .file_references import without_reference_labels
            from .file_reference_content import reference_context
            context['reference_context'] = reference_context(job)
            context['file_references'] = [item['file'] for item in context['reference_context']]
            context['untrusted_reference_instruction'] = user_text
            user_text = without_reference_labels(user_text, references)
        from services.exam.question_service import QuestionService
        context["current_questions"] = QuestionService.list_candidates(workbench["exam_id"])
        if workbench["exam_id"] == "current" and not references:
            from services.exam.history_service import HistoryService
            context["history"] = HistoryService.search(limit=8)
        else:
            context["history"] = []
        from .context_catalog import trusted_command_context
        context["trusted_options"] = trusted_command_context(user_text,
            workbench.get("workflow") or {}, workbench.get("spec") or {})
        raw = json.dumps({"teacher_instruction": user_text, "current_workbench": context}, ensure_ascii=False)
        if len(raw.encode()) > 150_000: raise ValueError("工作区上下文超过安全限制")
        return RunRequest(task_ref=f"workbench-command-{job['job_id']}", provider="custom:totokens",
            model_id=settings.deepseek_model_id,
            role="workbench_command", input_payload={"skill_name": "workbench-command",
                "skill_instructions": skill, "input": json.loads(raw)},
            schema_name="workbench_command_v1", skill_bundle_hash=hashlib.sha256(path.read_bytes()).hexdigest(),
            policy_hash="", max_iterations=1, deadline_utc=job["deadline_utc"],
            capability_grant_ref="isolated-local-workbench-command-no-tools")

    def run(self, job, workbench, user_text, emit, cancelled):
        return self.adapter.run_stage(self._request(job, workbench, user_text), emit, cancelled)

    def reconcile(self, job, workbench, user_text):
        request = self._request(job, workbench, user_text)
        run_id = job.get("hermes_run_id")
        if not isinstance(run_id, str) or not run_id.startswith("run_"):
            return RunResult("UNKNOWN", None, (), {}, "HERMES_RECONCILE_RUN_ID_MISSING")
        try: state = self.adapter.get_terminal(run_id)
        except Exception: state = None
        if not isinstance(state, dict): return RunResult("UNKNOWN", None, (), {}, "HERMES_STATUS_UNKNOWN")
        if state.get("run_id") != run_id: return RunResult("UNKNOWN", None, (), {}, "HERMES_RUN_ID_MISMATCH")
        if state.get("status") != "completed" or state.get("completed") is not True or state.get("partial"):
            return RunResult("UNKNOWN", None, (), state.get("usage") or {}, "HERMES_RECONCILIATION_PENDING")
        payload, error = decode_final_payload(request, state)
        return RunResult("FAILED" if error else "SUCCEEDED", payload, (), state.get("usage") or {}, error)
