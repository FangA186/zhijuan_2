"""Engine-neutral agent execution contract.

Single source of truth for the DTOs and Protocol the business layer uses to run
production Agent roles. `deepseek_harness` is the active engine; `hermes` remains
only as a legacy discriminator for read-only historical reconciliation, never as a
default dual-track. No engine implementation lives here; runtime selection belongs
to the factory and trusted configuration.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Literal, Mapping, Protocol

Role = Literal["layout_visual_reviewer", "word_layout_editor", "material_understanding", "error_explainer", "scope_prefill", "listening_material", "planner", "student_author", "author", "solver", "reviewer", "exam_reviewer", "template_search",
               "requirements_interpreter", "requirements_reviewer", "planner_repair", "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind", "workbench_command", "style_advisor", "answer_layout_reader", "material_image_reader", "draft_author", "paper_editor", "scoring_planner", "paper_reviewer", "draft_layout_mapper", "answer_author"]

Engine = Literal["deepseek_harness", "hermes"]


@dataclass(frozen=True)
class AgentRequest:
    task_ref: str
    provider: str
    model_id: str
    role: Role
    input_payload: Mapping[str, Any]
    schema_name: str
    skill_bundle_hash: str
    policy_hash: str
    max_iterations: int
    deadline_utc: str
    capability_grant_ref: str
    budget_group_id: str | None = None
    budget_required: bool = False
    vision_inputs: tuple[Mapping[str, str], ...] = field(default=(), repr=False)
    engine: Engine = "deepseek_harness"
    engine_version: str = ""
    idempotency_key: str = ""
    # Authorized source files for this task only; staged read-only into the
    # isolated workspace before dispatch. Never another task's answers/history.
    material_paths: tuple[str, ...] = field(default=(), repr=False)


@dataclass(frozen=True)
class AgentResult:
    status: Literal["SUCCEEDED", "FAILED", "CANCELLED", "TIMED_OUT", "BUDGET_EXCEEDED", "UNKNOWN"]
    payload: Mapping[str, Any] | None
    provider_request_ids: tuple[str, ...]
    usage: Mapping[str, Any]
    error_code: str | None
    # Set by the executing adapter; None means a manually built result (tests/fixtures)
    # and must not be treated as a dsh-produced result for accounting.
    engine: Engine | None = None
    engine_version: str = ""
    session_id: str = ""


class AgentExecutor(Protocol):
    def run_stage(
        self,
        request: AgentRequest,
        emit_event: Callable[[Mapping[str, Any]], None],
        cancellation_requested: Callable[[], bool],
    ) -> AgentResult:
        """Run one role stage. UNKNOWN requires backend reconciliation."""

    def cancel(self, task_ref: str) -> None:
        """Best-effort cancellation plus a mandatory local stop policy."""

    def get_terminal(self, run_ref: str, timeout: float | None = None) -> Mapping[str, Any] | None:
        """Read a previously admitted run's terminal state without dispatch.

        `run_ref` is the engine-native run/session reference recorded at admission
        (Hermes `run_*`, dsh session id). Returns a mapping with `run_id`,
        `status`, `completed`, `partial`, `output`, `usage` when terminal is
        provable; None when reconciliation must stay UNKNOWN. Never dispatches.
        """

    def health(self) -> Mapping[str, Any]:
        """Pinned engine commit/version and capability checks."""

    def capabilities(self) -> Mapping[str, Any]:
        """Report tested limits; must not imply untested capabilities."""

    def require_isolated(self, role: str) -> None:
        """Raise `RuntimeError` when this engine cannot prove the role's isolation.

        Isolation is an engine property (dedicated gateway vs. isolated subprocess
        home/workspace), not a URL comparison performed by business modules.
        """