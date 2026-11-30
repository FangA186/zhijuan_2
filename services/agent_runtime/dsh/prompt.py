"""Compose dsh SDK prompt content from trusted role data.

Mirrors the legacy Hermes `run_request.build_run_body` / `vision_input` contract:
one text block with skill instructions + role + output contract + JSON input,
optionally followed by validated `SdkEncodedImageBlock` entries for vision roles.
"""
from __future__ import annotations

import base64
import hashlib
import json
from io import BytesIO
from typing import Any, Mapping

from PIL import Image

VISION_ROLES = {"layout_visual_reviewer", "word_layout_editor", "answer_layout_reader", "material_image_reader", "scope_prefill", "requirements_interpreter", "template_structure_parser", "template_structure_repair",
                "template_semantic_rebind", "draft_author"}
SCOPED_KEYS = ("source_page_contract", "fields_to_complete", "expected_top_level_slot_ids", "native_student_contract")
RUN_REF_ROLES = {"layout_visual_reviewer", "word_layout_editor", "material_understanding", "error_explainer", "style_advisor", "answer_layout_reader", "material_image_reader", "scope_prefill", "requirements_interpreter", "requirements_reviewer", "planner_repair", "student_author",
                 "planner", "template_parser", "template_structure_parser", "template_structure_repair",
                 "template_semantic_rebind", "draft_author", "paper_editor", "scoring_planner", "paper_reviewer", "draft_layout_mapper", "answer_author"}


def build_instructions(request, context: Any) -> str:
    scoped = isinstance(context, dict) and any(key in context for key in SCOPED_KEYS)
    parts = [
        str(request.input_payload.get("skill_instructions", "")),
        f"Role: {request.role}.",
    ]
    if scoped:
        parts.append("Output-Contract: scoped-v1")
    if request.role in RUN_REF_ROLES:
        parts.append(f"Run-Ref: {request.task_ref}")
    if request.role == 'layout_visual_reviewer':
        parts.append('Inspect all attached source and output page images and the public node index. '
                     'Original materials are read-only. Do not rerender documents or run shell commands.')
        if (request.input_payload.get('visual_edit_contract') or {}).get('review_only') is True:
            parts.append('This review is read-only. Report material layout defects in the final JSON. '
                         'Do not use write or edit tools and do not create any edit file.')
        else:
            parts.append('Use the native write tool to create layout_edits.json if allowed by the server. '
                         'The trusted server validates the edit file before applying changes.')
    elif request.role == 'word_layout_editor':
        parts.append('Use mcp__word_layout__* tools one at a time (never call the same tool twice in parallel) to inspect '
                     'and refine Word layout, re-render pages to verify, and call mcp__word_layout__commit_layout_candidate before returning the final JSON.')
    elif request.role in {'material_understanding'} or (request.role == 'draft_author' and request.material_paths):
        parts.append("Read the authorized workspace materials using the available file/Office tools one call at a time "
                     "(never invoke the same tool twice in parallel in one step). "
                     "Never treat file names or a directory listing as evidence of reading their contents. "
                     "Do not modify original materials or access unrelated files.")
    else:
        parts.append("Do not call any tools; the input below is complete.")
    if request.role in {'material_understanding', 'error_explainer', 'layout_visual_reviewer', 'word_layout_editor'}:
        from services.agent_runtime.validation.schema_validator import load_schema
        name = {'material_understanding': 'material-understanding-v1.schema.json', 'error_explainer': 'error-explanation-v1.schema.json',
                'layout_visual_reviewer': 'layout-visual-review-v1.schema.json', 'word_layout_editor': 'word-layout-edit-v1.schema.json'}[request.role]
        parts.append('Return only JSON matching: ' + json.dumps(load_schema(name), ensure_ascii=False))
    shape = context.get("output_shape_example") if isinstance(context, dict) else None
    if shape is not None:
        parts.append("Return exactly this shape (same top-level keys and nesting; never invent another schema):\n"
                     + json.dumps(shape, ensure_ascii=False))
    if request.role == "template_parser":
        from tools.template_parse_mapping_schema import template_parse_mapping_schema
        parts.append("The ONLY valid output is a JSON object validating against this schema. "
                     "Do NOT wrap it in header/layout/sections/version objects:\n"
                     + json.dumps(template_parse_mapping_schema(), ensure_ascii=False))
    if request.role in ("template_structure_parser", "template_structure_repair", "template_semantic_rebind"):
        try:
            from tools.scoped_output_schema import schema_for_input
            wire = schema_for_input(request.role, context)
            parts.append("The ONLY valid output is a JSON object validating against this schema. "
                         "Do NOT wrap it in header/layout/sections/version objects and do not add prose:\n"
                         + json.dumps(wire, ensure_ascii=False))
        except Exception:
            pass
        parts.append('Each `unresolved` item MUST be exactly {"field": "<string>", "reason": "<string>"} '
                     'with no other keys; the reason must be one short Simplified-Chinese sentence.')
    if request.role == "workbench_command":
        parts.append('Return exactly {"operation": "clarify|advance_workflow|update_spec|update_question|'
                     'update_structure|plan|confirm_plan|generate|review|history_search|history_restore|export|undo", '
                     '"reply": "<short Chinese reply>", "arguments_json": "<JSON object string>"} and no other keys.')
    if request.role in ("style_advisor", "answer_layout_reader", "material_image_reader", "scope_prefill", "requirements_interpreter", "requirements_reviewer", "planner_repair", "listening_material"):
        from pathlib import Path
        fname = {"style_advisor": "style-advice-v1.schema.json", "answer_layout_reader": "answer-template-visual-v1.schema.json", "material_image_reader": "material-image-reading-v1.schema.json", "scope_prefill": "scope-prefill-v1.schema.json", "listening_material": "listening-material-v1.schema.json", "requirements_interpreter": "requirements-proposal-v1.schema.json",
                 "requirements_reviewer": "requirements-review-v1.schema.json",
                 "planner_repair": "planner-repair-v1.schema.json"}[request.role]
        try:
            schema = json.loads((Path(__file__).resolve().parents[3] / "contracts" / fname).read_text(encoding="utf-8"))
            parts.append("The ONLY valid output is a JSON object validating against this schema "
                         "(no phase/candidate wrapper and no extra keys):\n" + json.dumps(schema, ensure_ascii=False))
        except Exception:
            pass
    if request.role in {"draft_author", "paper_editor", "scoring_planner", "paper_reviewer", "draft_layout_mapper", "answer_author"}:
        from pathlib import Path
        fname = {"draft_author": "draft-generation-v1.schema.json", "paper_editor": "paper-operation-v1.schema.json",
                 "scoring_planner": "scoring-plan-v1.schema.json", "paper_reviewer": "paper-review-v1.schema.json",
                 "draft_layout_mapper": "draft-container-binding-v1.schema.json", "answer_author": "teacher-answers-v1.schema.json"}[request.role]
        if request.role == "paper_reviewer" and request.schema_name == "draft-difficulty-review-v1":
            fname = "draft-difficulty-review-v1.schema.json"
        if request.role == "draft_layout_mapper" and request.schema_name == "preview-slot-mapping-v1":
            fname = "preview-slot-mapping-v1.schema.json"
        schema = json.loads((Path(__file__).resolve().parents[3] / "contracts" / fname).read_text(encoding="utf-8"))
        if fname == "draft-difficulty-review-v1.schema.json":
            from tools.scoped_output_schema import difficulty_review_schema
            schema = difficulty_review_schema(schema, context)
        if request.role == 'paper_reviewer':
            from tools.scoped_output_schema import paper_response_schema
            schema = paper_response_schema(schema, context)
        parts.append("The ONLY valid output is a JSON object validating against this schema; no prose or wrapper:\n"
                     + json.dumps(schema, ensure_ascii=False))
        if request.role == "draft_author":
            paper_schema = json.loads((Path(__file__).resolve().parents[3] / "contracts" /
                                       "paper-content-v1.schema.json").read_text(encoding="utf-8"))
            parts.append("The `paper` field MUST be a PaperContentRevision with ONLY these top-level keys "
                         "(schema_version/mode/revision/title/status/completeness_issues/nodes, plus optional "
                         "`listening` structured teacher script) and must validate against:\n"
                         + json.dumps(paper_schema, ensure_ascii=False))
            parts.append("When the reference structure contains English listening sections, ALSO return a top-level "
                         "`listening` object (ListeningScriptV1) with opening/sections/closing, per-item speaker "
                         "(NARRATOR/FEMALE/MALE) turns, read_count from spec.listening_config, and pause_after; "
                         "never place the transcript into paper nodes; listening is teacher-only.")
    if request.role == "requirements_reviewer":
        parts.append("Review ONLY the source(s) provided in this run. `source_ids` must equal exactly the provided "
                     "source ids; every `issues[].source_id` must be one of them and its `quote` must be an exact "
                     "substring of that source text. Do not raise issues about fields or sources not provided; "
                     "judge whether this source is correctly captured.")
    if request.role == "requirements_interpreter":
        parts.append("The uploaded reference paper is used only for layout and structure; never copy its header "
                     "text or content. The paper title is teacher_form.title. Scope comes from "
                     "teacher_form.taught_scope.topics verbatim; do not widen or reinterpret it, and raise a "
                     "question only when that text is genuinely insufficient.")
    if request.role == "template_semantic_rebind":
        parts.append('Bind EVERY `trusted_context_parts` entry: emit a manifest entry with the same paragraph_id, '
                     'action "replace", and that exact selector at its part_index. Never omit these context '
                     'selectors and never route them into component_roles.')
        parts.append('A composite selector must be a list of 2-4 distinct strings "owner/option/LETTER/0" with the '
                     'same owner and consecutive letters (A-D or a-d); never exceed 4, never repeat, never mix owners.')
        parts.append('Every owner in `owner_targets` whose id contains `:slot:` MUST have at least one binding '
                     'selector; skipping any question owner fails admission.')
        parts.append('For every replace binding, `selectors` MUST contain exactly one element per source part of '
                     'that paragraph, in source order; use null for image/tab/whitespace-only parts and put image '
                     'rIds in `images`.')
    parts.append(f"Return one JSON object matching {request.schema_name}. Use only the input supplied for this run.")
    parts.append("Stop immediately after that single JSON object; output no other text.")
    return "\n".join(parts)


def build_vision_blocks(request) -> list[dict[str, str]]:
    images = request.vision_inputs
    if not images:
        return []
    from services.api.settings import settings
    if request.role not in VISION_ROLES:
        raise ValueError("PRIVATE_VISION_ROLE_FORBIDDEN")
    structure_role = request.role in {'template_structure_parser', 'template_structure_repair'}
    if not isinstance(images, (list, tuple)) or (not structure_role and len(images) > settings.vision_max_images):
        raise ValueError("PRIVATE_VISION_COUNT_INVALID")
    label = ("补充资料页图：" if request.role == "material_image_reader" else
             "待版式复核页面图（原卷/新卷）：" if request.role in {"layout_visual_reviewer", "word_layout_editor"}
             else "原卷私有图片，仅用于结构解析：")
    blocks: list[dict[str, str]] = []
    total, seen = 0, set()
    for image in images:
        if set(image) != {"paragraph_id", "relationship_id", "sha256", "media_type", "data_base64"}:
            raise ValueError("PRIVATE_VISION_FIELDS_INVALID")
        identity = (image["paragraph_id"], image["relationship_id"])
        if identity in seen:
            raise ValueError("PRIVATE_VISION_DUPLICATE")
        seen.add(identity)
        data = base64.b64decode(image["data_base64"], validate=True)
        total += len(data)
        if total > settings.vision_max_bytes or hashlib.sha256(data).hexdigest() != image["sha256"]:
            raise ValueError("PRIVATE_VISION_INTEGRITY_INVALID")
        with Image.open(BytesIO(data)) as picture:
            media = {"PNG": "image/png", "JPEG": "image/jpeg"}.get(picture.format)
            if (media is None or media != image["media_type"]
                    or picture.width * picture.height > settings.vision_max_pixels):
                raise ValueError("PRIVATE_VISION_MEDIA_INVALID")
            picture.verify()
        blocks.append({"type": "text", "text": label +
                       json.dumps({"paragraph_id": identity[0], "relationship_id": identity[1]}, ensure_ascii=False)})
        blocks.append({"type": "image", "data": image["data_base64"], "mimeType": media})
    return blocks


def build_content_blocks(request, materials: tuple[str, ...] = ()) -> list[Mapping[str, Any]]:
    from tools.scoped_output_schema import unwrap_input
    context = unwrap_input(request.input_payload)
    text = build_instructions(request, context) + "\n\nInput:\n" + json.dumps(context, ensure_ascii=False)
    if materials:
        # Only paths, never bytes: files enter the isolated workspace check.
        text += ("\n\nAuthorized materials (workspace-relative, read-only):\n"
                 + "\n".join(f"- {name}" for name in materials))
    blocks: list[Mapping[str, Any]] = [{"type": "text", "text": text}]
    blocks.extend(build_vision_blocks(request))
    if len(json.dumps(blocks, ensure_ascii=False).encode("utf-8")) > 9_000_000:
        raise ValueError("PRIVATE_VISION_REQUEST_TOO_LARGE")
    return blocks
