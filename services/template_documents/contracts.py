"""Strict v2 TemplateDocument validation and safe structure projection."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import jsonschema

_SCHEMA = Path(__file__).resolve().parents[2] / "contracts/template-document-v2.schema.json"


class DocumentError(ValueError):
    pass


def document_assets(source_assets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Project private storage refs into the public v2 document asset shape."""
    return [{"id": item["asset_id"], **{key: item[key] for key in ("filename", "media_type", "role") if key in item}}
            for item in source_assets]


def validate_document(document: dict[str, Any], template_id: str,
                      source_ids: set[str], asset_ids: set[str]) -> dict[str, Any]:
    try:
        jsonschema.validate(document, json.loads(_SCHEMA.read_text(encoding="utf-8")))
    except jsonschema.ValidationError as exc:
        raise DocumentError(f"TemplateDocument v2 invalid at {list(exc.absolute_path)}") from exc
    if document["template_id"] != template_id:
        raise DocumentError("template_id mismatch")
    seen: set[str] = set()
    cited: set[str] = set()

    def add_id(value: str) -> None:
        if value in seen:
            raise DocumentError(f"duplicate stable id: {value}")
        seen.add(value)

    def blocks(items: list[dict[str, Any]]) -> None:
        for block in items:
            add_id(block["id"])
            anchor = block["source_anchor"]
            if anchor and anchor["asset_id"] is not None and anchor["asset_id"] not in asset_ids:
                raise DocumentError("block references unknown source asset")
            if anchor and anchor["asset_id"] is None and block.get("origin") == "source":
                raise DocumentError("source block lacks its original anchor")
            cited.update(block.get("source_ids", []))
            if block.get("asset_id") and block["asset_id"] not in asset_ids:
                raise DocumentError("block references unknown media asset")
            if block.get("origin") == "teacher" and block.get("source_ids"):
                raise DocumentError("teacher-created block cannot claim source segments")

    def question(item: dict[str, Any], material_ids: set[str]) -> None:
        add_id(item["id"])
        if set(item["material_ids"]) - material_ids:
            raise DocumentError("question references unknown material")
        blocks(item["blocks"])
        for option in item["options"]:
            add_id(option["id"])
            blocks(option["blocks"])
        for child in item["children"]:
            question(child, material_ids)

    add_id(document["document"]["id"])
    blocks(document["document"]["blocks"])
    for section in document["sections"]:
        add_id(section["id"])
        blocks(section["blocks"])
        for material in section["materials"]:
            add_id(material["id"])
            blocks(material["blocks"])
        material_ids = {item["id"] for item in section["materials"]}
        for item in section["questions"]:
            question(item, material_ids)
    for issue in document["unresolved"]:
        add_id(issue["id"])
        cited.update(issue["source_ids"])
    handling = [item["source_id"] for item in document["source_handling"]]
    if len(handling) != len(set(handling)) or set(handling) - source_ids:
        raise DocumentError("invalid source handling ledger")
    if cited - source_ids:
        raise DocumentError("document references unknown source segments")
    if set(item["id"] for item in document["assets"]) - asset_ids:
        raise DocumentError("document references unknown assets")
    return document


def _leaf_questions(question: dict[str, Any], inherited_materials=(), inherited_group=False):
    materials = list(dict.fromkeys([*inherited_materials, *question["material_ids"]]))
    is_group = inherited_group or question["kind"] == "material_group" or bool(materials)
    if question["children"]:
        for child in question["children"]:
            yield from _leaf_questions(child, materials, is_group)
    else:
        yield question, materials, is_group


def public_structure(document: dict[str, Any]) -> dict[str, Any]:
    sections = []
    for section in document["sections"]:
        leaves = [leaf for question in section["questions"] for leaf in _leaf_questions(question)]
        if not leaves:
            raise DocumentError("cannot confirm an empty section")
        if len(leaves) > 200 or len(section["title"]) > 120 or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", section["id"]):
            raise DocumentError("section exceeds the legacy planning limits")
        kinds = {question["kind"] for question, _, _ in leaves}
        has_group = any(group or materials for _, materials, group in leaves)
        if any(kind not in {"single_choice", "multiple_choice", "true_false", "fill_blank", "solution", "short_answer", "essay"} for kind in kinds):
            raise DocumentError("section contains a non-leaf question type")
        slot_rows = []
        grouped_slots = {}
        previous_materials = None
        current_group_id = None
        group_index = 0
        for index, (question, materials, grouped) in enumerate(leaves, 1):
            # ponytail: joint source materials become one generation unit; add a public multi-material contract only if they need independent generation semantics.
            material_key = tuple(sorted(set(materials)))
            in_group = grouped or bool(material_key)
            if in_group:
                if current_group_id is None or material_key != previous_materials:
                    group_index += 1
                    current_group_id = f"mg_{section['id']}_{group_index}"
                group_id = current_group_id
                previous_materials = material_key
            else:
                group_id = None
                current_group_id = None
                previous_materials = None
            if (question["kind"] == "material_group" or question["score_x100"] is None
                    or question["score_x100"] <= 0 or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", question["id"])):
                raise DocumentError("question kind, score, or stable ID cannot be projected")
            slot = {"slot_id": question["id"], "order": index,
                    "question_type": question["kind"], "score_x100": question["score_x100"],
                    "material_group_id": group_id}
            slot_rows.append(slot)
            if group_id:
                grouped_slots.setdefault(group_id, []).append(question["id"])
        total = sum(item["score_x100"] for item in slot_rows)
        # Keep the section enum representative; each slot carries its actual leaf kind.
        section_type = "material_group" if has_group else leaves[0][0]["kind"]
        sections.append({"section_id": section["id"], "order": len(sections) + 1, "title": section["title"],
            "question_type": section_type, "count": len(slot_rows), "count_source": "document",
            "total_score_x100": total, "scores_source": "document",
            "item_scores_x100": [item["score_x100"] for item in slot_rows], "slots": slot_rows,
            "material_groups": [{"group_id": group_id, "slot_ids": slot_ids}
                                for group_id, slot_ids in grouped_slots.items()]})
    return {"schema_version": 1, "title": document["document"]["title"],
            "duration_minutes": document["document"]["duration_minutes"],
            "total_score_x100": document["document"]["total_score_x100"],
            "total_score_source": "document", "sections": sections, "answer_visibility": "teacher_only"}
