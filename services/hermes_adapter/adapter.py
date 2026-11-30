"""Business-facing adapter backed exclusively by the pinned Hermes Runs gateway."""
from __future__ import annotations

import os
import uuid
from typing import Any, Callable, Mapping

from reference_code.adapter_contract import RunRequest, RunResult
from .http_adapter import HermesHttpAdapter
from .skills_loader import load_skill


class HermesDeepSeekAdapter:
    def __init__(self, api_key: str | None = None, base_url: str | None = None,
                 default_model: str | None = None, timeout: float = 60.0,
                 transport: HermesHttpAdapter | None = None):
        # Legacy arguments remain accepted, but only Hermes credentials reach this adapter.
        from tools.live_budget_responses import MODEL
        self.default_model = default_model or os.getenv("ZHIJUAN_GPT_MODEL_ID", MODEL)
        self.timeout = timeout
        self._transport = transport or HermesHttpAdapter()
        self._template_parser_transport = transport or HermesHttpAdapter(
            base_url=os.getenv("HERMES_TEMPLATE_PARSER_API_BASE_URL", ""),
            api_key=os.getenv("HERMES_TEMPLATE_PARSER_API_KEY", ""),
        )
        self._solver_transport = transport or HermesHttpAdapter(
            base_url=os.getenv("HERMES_SOLVER_API_BASE_URL", ""),
            api_key=os.getenv("HERMES_SOLVER_API_KEY", ""),
        )
        self.api_key = self._transport.api_key
        self.base_url = self._transport.base_url

    def health(self) -> Mapping[str, Any]:
        return {"agent_framework": "hermes", "provider": "custom:totokens",
                "model_id": self.default_model, "api_configured": bool(self._transport.api_key),
                "solver_gateway_configured": bool(self._solver_transport.base_url and self._solver_transport.api_key
                                                  and self._solver_transport.base_url != self._transport.base_url),
                "template_parser_gateway_configured": bool(
                    self._template_parser_transport.base_url and self._template_parser_transport.api_key
                    and self._template_parser_transport.base_url not in {self._transport.base_url, self._solver_transport.base_url}),
                **self._transport.health()}

    def capabilities(self) -> Mapping[str, Any]:
        return self._transport.capabilities()

    def cancel(self, task_ref: str) -> None:
        seen = set()
        for transport in (self._transport, self._solver_transport, self._template_parser_transport):
            if id(transport) not in seen:
                seen.add(id(transport))
                transport.cancel(task_ref)

    def get_terminal(self, run_ref: str, timeout: float | None = None):
        """Legacy read-only reconciliation across the configured gateways."""
        seen = set()
        for transport in (self._transport, self._solver_transport, self._template_parser_transport):
            if id(transport) in seen:
                continue
            seen.add(id(transport))
            native = transport.get_terminal(run_ref, timeout=timeout)
            if native is not None:
                return native
        return None

    def require_isolated(self, role: str) -> None:
        """Legacy isolation proof: dedicated parser/solver gateways via env config."""
        if role == "solver":
            solver = self._solver_transport
            if (not solver.base_url or not solver.api_key
                    or solver.base_url.rstrip("/") == self._transport.base_url.rstrip("/")):
                raise RuntimeError("独立 solver Hermes profile 未配置")
            return
        if role in {"template_parser", "template_structure_parser",
                    "template_structure_repair", "template_semantic_rebind"}:
            transport = self._template_parser_transport
            url = os.getenv("HERMES_TEMPLATE_PARSER_API_BASE_URL", "").rstrip("/")
            key = os.getenv("HERMES_TEMPLATE_PARSER_API_KEY", "")
            author = self._transport.base_url.rstrip("/")
            solver = self._solver_transport.base_url.rstrip("/")
            if not url or not key or url in {author, solver}:
                raise RuntimeError("独立 template_parser Hermes profile 未配置")
            if transport.base_url.rstrip("/") != url:
                raise RuntimeError("template_parser transport 未指向专用 profile")

    def run_stage(self, request: RunRequest,
                  emit_event: Callable[[Mapping[str, Any]], None] = lambda _: None,
                  cancellation_requested: Callable[[], bool] = lambda: False) -> RunResult:
        from dataclasses import replace
        request = replace(request, provider="custom:totokens", model_id=self.default_model)
        skill = load_skill({
            "requirements_interpreter": "requirements-interpreter", "requirements_reviewer": "requirements-reviewer", "planner_repair": "planner-repair",
            "student_author": "student-question-author", "planner": "exam-planner", "author": "question-author",
            "solver": "blind-solver", "reviewer": "question-reviewer",
            "exam_reviewer": "exam-reviewer", "template_search": "template-search",
            "template_parser": "template-parser", "template_structure_parser": "template-structure-parser",
            "template_structure_repair": "template-structure-parser",
            "template_semantic_rebind": "template-semantic-rebind",
            "workbench_command": "workbench-command", "draft_author": "draft-author", "material_image_reader": "material-image-reader", "answer_layout_reader": "answer-layout-reader", "style_advisor": "style-advisor",
            "paper_editor": "paper-editor", "scoring_planner": "scoring-planner",
            "paper_reviewer": "paper-reviewer", "draft_layout_mapper": "draft-layout-mapper", "answer_author": "answer-author",
        }[request.role])
        scoped = replace(request, input_payload={
            "skill_name": skill.name,
            "skill_instructions": skill.system_prompt,
            "input": dict(request.input_payload),
        })
        selected = {"solver": self._solver_transport, "template_parser": self._template_parser_transport,
                    "template_structure_parser": self._template_parser_transport,
                    "template_structure_repair": self._template_parser_transport,
                    "template_semantic_rebind": self._template_parser_transport}.get(request.role, self._transport)
        if request.role == "solver" and (not selected.base_url or selected.base_url == self._transport.base_url):
            return RunResult("FAILED", None, (), {}, "HERMES_SOLVER_ISOLATION_NOT_CONFIGURED")
        if request.role == "template_parser" and (not selected.base_url or not selected.api_key or selected.base_url in {self._transport.base_url, self._solver_transport.base_url}):
            return RunResult("FAILED", None, (), {}, "HERMES_TEMPLATE_PARSER_ISOLATION_NOT_CONFIGURED")
        if request.role in {"template_structure_parser", "template_structure_repair", "template_semantic_rebind"} and (not selected.base_url or not selected.api_key or selected.base_url in {self._transport.base_url, self._solver_transport.base_url}):
            return RunResult("FAILED", None, (), {}, "HERMES_TEMPLATE_STRUCTURE_ISOLATION_NOT_CONFIGURED")
        reserved = False
        budget = None
        if scoped.budget_group_id:
            from services.requirements.budget import ExamTokenBudget, BudgetUnavailable
            budget = ExamTokenBudget()
            try: reserved = budget.reserve(scoped)
            except (BudgetUnavailable, RuntimeError):
                return RunResult('BUDGET_EXCEEDED', None, (), {}, 'EXAM_TOKEN_BUDGET_UNAVAILABLE')
        result = selected.run_stage(scoped, emit_event, cancellation_requested)
        if reserved: budget.settle(scoped, result)
        return result

    def execute_author_role(self, slot_spec: dict[str, Any], stage: str,
                            subject: str, model_id: str = "deepseek-flash") -> dict[str, Any]:
        result = self.run_stage(RunRequest(
            task_ref=f"author-{uuid.uuid4().hex}", provider="custom:totokens", model_id=model_id,
            role="author", input_payload={"stage": stage, "subject": subject, "slot": slot_spec},
            schema_name="candidate", skill_bundle_hash="", policy_hash="",
            max_iterations=1, deadline_utc="", capability_grant_ref=""))
        if result.status != "SUCCEEDED" or result.payload is None:
            raise RuntimeError(result.error_code or result.status)
        return dict(result.payload)

    def execute_solver_role(self, public_question: dict[str, Any],
                            model_id: str = "deepseek-flash") -> dict[str, Any]:
        result = self.run_stage(RunRequest(
            task_ref=f"solver-{uuid.uuid4().hex}", provider="custom:totokens", model_id=model_id,
            role="solver", input_payload={"public_question": public_question},
            schema_name="blind_solver", skill_bundle_hash="", policy_hash="",
            max_iterations=1, deadline_utc="", capability_grant_ref=""))
        if result.status != "SUCCEEDED" or result.payload is None:
            raise RuntimeError(result.error_code or result.status)
        return dict(result.payload)

    def _call_deepseek_chat(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("Direct provider calls are disabled; use Hermes run_stage")

    async def stream_deepseek_chat_async(self, *args: Any, **kwargs: Any):
        raise RuntimeError("Direct provider streaming is disabled; use Hermes run events")
        yield
