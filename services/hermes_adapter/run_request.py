"""Build the fixed Responses-backed Hermes Runs request from trusted role data."""
from __future__ import annotations

import json

from reference_code.adapter_contract import RunRequest
from tools.live_budget_responses import PROVIDER, configured_model


def build_run_body(request: RunRequest) -> dict:
    from .vision_input import build_user_input
    from tools.scoped_output_schema import unwrap_input
    context = unwrap_input(request.input_payload)
    scoped = isinstance(context, dict) and any(key in context for key in
        ('source_page_contract', 'fields_to_complete', 'expected_top_level_slot_ids', 'native_student_contract'))
    return {
        "provider": PROVIDER,
        "model": configured_model(),
        "model_options": {"reasoning_effort": "high" if request.role == "student_author" else "xhigh"},
        "instructions": (
            str(request.input_payload.get("skill_instructions", "")) + "\n"
            f"Role: {request.role}.\n"
            + ('Output-Contract: scoped-v1\n' if scoped else '')
            + (f"Run-Ref: {request.task_ref}\n" if request.role in {"requirements_interpreter", "requirements_reviewer", "planner_repair", "student_author", "planner", "template_parser", "template_structure_parser", "template_structure_repair", "template_semantic_rebind", "style_advisor", "answer_layout_reader", "material_image_reader", "draft_author", "paper_editor", "scoring_planner", "paper_reviewer", "draft_layout_mapper", "answer_author"} else "")
            + f"Return one JSON object matching {request.schema_name}. Use only the input supplied for this run."
        ),
        "input": build_user_input(request,
            json.dumps(context, ensure_ascii=False)),
    }
