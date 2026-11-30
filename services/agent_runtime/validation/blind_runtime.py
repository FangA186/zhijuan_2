"""Blind solver runtime with strict isolation guarantees (engine-neutral).

Invariant:
- Blind solver NEVER receives reference answers, explanations, or authoring scratchpads.
- Any attempt to pass private fields triggers a hard SecurityIsolationError.
"""
from __future__ import annotations

import copy
import time
from typing import Any
from uuid import uuid4

from .schema_validator import validate_public_question
from .comparator import compare_answers, BlindSolveReport


class SecurityIsolationError(RuntimeError):
    """Raised when an attempt is made to leak private answers into the blind solver."""


class BlindSolverRuntime:
    def __init__(self, adapter: Any):
        self.adapter = adapter

    def prepare_blind_input(self, question_public: dict[str, Any]) -> dict[str, Any]:
        """Strip any private fields and validate public question schema."""
        # Reject private keys at every depth, including material and child blocks.
        forbidden_fields = {
            "private", "answers", "solution", "rubric", "accepted_answers",
            "correct_option_ids", "answer_text", "explanation", "scoring_rubric", "scoring_mode", "partial_score_x100",
        }

        def reject_private(value: Any) -> None:
            if isinstance(value, dict):
                for key, child in value.items():
                    if key in forbidden_fields:
                        raise SecurityIsolationError(f"Forbidden blind-solver field: {key}")
                    reject_private(child)
            elif isinstance(value, list):
                for child in value:
                    reject_private(child)

        reject_private(question_public)

        # Deep copy to ensure no shared memory references
        clean_input = copy.deepcopy(question_public)
        validate_public_question(clean_input)
        return clean_input

    def run_blind_solve(self, question_candidate: dict[str, Any],
                        model_id: str = "deepseek-flash") -> BlindSolveReport:
        """Run independent blind solve and compare against candidate reference answer."""
        public_data = question_candidate.get("public")
        if not public_data:
            raise ValueError("Candidate missing 'public' field")

        # Ensure no answer leakage
        isolated_input = self.prepare_blind_input(public_data)

        # Retrieve reference answer for later comparison
        private_data = question_candidate.get("private", {})
        answers = private_data.get("answers", [])
        ans_obj = answers[0] if answers else {}
        ref_opts = ans_obj.get("correct_option_ids", []) or ans_obj.get("selected_option_ids", [])
        ref_ans = ""
        if ans_obj.get("accepted_answers"):
            ref_ans = ans_obj["accepted_answers"][0].get("value", "")
        elif ans_obj.get("answer_text"):
            ref_ans = ans_obj.get("answer_text", "")

        start_time = time.perf_counter()
        from ..contract import AgentRequest
        result = self.adapter.run_stage(AgentRequest(
            task_ref=f"solver-{uuid4().hex}", provider="deepseek-official", model_id=model_id,
            role="solver", input_payload={"public_question": isolated_input},
            schema_name="blind_solver", skill_bundle_hash="", policy_hash="",
            max_iterations=1, deadline_utc="", capability_grant_ref=""))
        if result.status != "SUCCEEDED" or result.payload is None:
            raise RuntimeError(result.error_code or result.status)
        payload = dict(result.payload)

        duration_ms = int((time.perf_counter() - start_time) * 1000)

        derived_ans = payload.get("derived_answer", "")
        derived_opts = payload.get("selected_option_ids", [])
        steps = payload.get("steps", [])

        return compare_answers(
            reference_answer=ref_ans,
            reference_option_ids=ref_opts,
            derived_answer=derived_ans,
            derived_option_ids=derived_opts,
            model_id=model_id,
            duration_ms=duration_ms,
            steps=steps,
        )