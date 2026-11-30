"""Validate compact AI semantics and hydrate exact source text server-side."""
from __future__ import annotations

import copy
import json
import re

from .contracts import document_assets
from .validation import DocumentUnconfirmable
from .parse_mapping_validation import check_mapping
from .parse_mapping_issues import add_mapping_issues

MAX_TEMPLATE_PARSE_INPUT_BYTES = 80000


def compact_source_input(segments, template_id, limit=MAX_TEMPLATE_PARSE_INPUT_BYTES):
    aliases, compact = {}, []
    for segment in segments:
        if segment.get("visual_fallback"):
            continue
        alias = f"s{len(aliases) + 1:03d}"
        aliases[alias] = segment["source_id"]
        row = {"source_id": alias, "kind": segment.get("kind", "text")}
        if isinstance(segment.get("text"), str):
            row["text"] = segment["text"]
        cell = segment.get("table_cell")
        locator = [cell.get("id"), cell.get("row"), cell.get("column")] if isinstance(cell, dict) else cell
        if isinstance(locator, list) and len(locator) == 3 and all(
                isinstance(value, (str, int)) and not isinstance(value, bool) for value in locator):
            row["table_cell"] = locator
        compact.append(row)
    serialized = json.dumps({"template_id": template_id, "source_segments": compact,
        "context_only_segments": []}, ensure_ascii=False)
    if len(serialized.encode("utf-8")) > limit:
        raise DocumentUnconfirmable("原文过长，暂不能完整解析；原件已保留，请换一份较短的完整参考卷。")
    return compact, aliases


def hydrate_mapping(mapping, segments, aliases, assets, expected_template_id):
    _validated_nodes, assignments = check_mapping(mapping, expected_template_id, aliases)
    mapping = _sanitize_labels(mapping, segments, aliases)
    nodes = {node["id"]: node for node in mapping["nodes"]}
    sources = {segment["source_id"]: segment for segment in segments}
    document = {"schema_version": 2, "template_id": expected_template_id, "source_kind": "upload",
        "document": {"id": f"{expected_template_id}:document", "title": mapping["document_title"],
            "duration_minutes": mapping["duration_minutes"], "total_score_x100": mapping["total_score_x100"],
            "blocks": [], "source_ids": []}, "sections": [], "assets": document_assets(assets),
        "unresolved": [], "source_handling": []}
    containers = {}
    def depth(node):
        return 0 if node["parent_id"] is None else depth(nodes[node["parent_id"]]) + 1

    for node in sorted(nodes.values(), key=lambda item: (depth(item), item["order"], item["id"])):
        parent = containers.get(node["parent_id"])
        if node["kind"] == "section":
            value = {"id": node["id"], "title": node["title"], "score_x100": node["score_x100"],
                "blocks": [], "materials": [], "questions": []}
            document["sections"].append(value)
        elif node["kind"] == "material":
            value = {"id": node["id"], "blocks": []}
            parent["materials"].append(value)
        elif node["kind"] == "question":
            value = {"id": node["id"], "number_label": node["label"], "kind": node["question_kind"],
                "score_x100": node["score_x100"], "blocks": [], "material_ids": node["material_ids"],
                "children": [], "options": []}
            collection = "questions" if nodes[node["parent_id"]]["kind"] == "section" else "children"
            parent[collection].append(value)
        else:
            value = {"id": node["id"], "label": node["label"], "blocks": []}
            parent["options"].append(value)
        containers[node["id"]] = value
    private_answers, private_unclassified = {}, []
    source_order = {segment["source_id"]: index for index, segment in enumerate(segments)}
    grouped = {}
    for alias, source_id in aliases.items():
        destination, node, is_math = assignments[alias]
        grouped.setdefault((destination, node), []).append((source_order[source_id], source_id, is_math))
    for (destination, node), rows in grouped.items():
        for _, source_id, is_math in sorted(rows):
            segment = sources[source_id]
            if is_math and segment.get("kind") == "image":
                raise DocumentUnconfirmable("图像来源不能映射为公式文本")
            block = _hydrate_block(segment, is_math, source_id)
            if destination == "document":
                document["document"]["blocks"].append(block)
                document["document"]["source_ids"].append(source_id)
                disposition, node_id = "document", None
            elif destination == "node":
                containers[node]["blocks"].append(block)
                disposition, node_id = "document", node
            elif destination == "answer":
                private_answers.setdefault(node, []).append(block)
                disposition, node_id = "answer", node
            else:
                private_unclassified.append(_private_source(segment, source_id))
                document["unresolved"].append({"id": f"review:{source_id}", "kind": "unclassified_source",
                    "node_id": None, "field": None, "reason": "原文归属待教师核对。", "source_ids": [source_id]})
                disposition, node_id = "unclassified", None
            document["source_handling"].append({"source_id": source_id, "disposition": disposition,
                "node_id": node_id, "reason": None, "teacher_acknowledged": False})
    answers = [{"question_id": question_id, "source_ids": [block["source_ids"][0] for block in blocks],
        "blocks": blocks} for question_id, blocks in private_answers.items()]
    add_mapping_issues(document, mapping, assignments, aliases)
    return {"document": document, "answers": answers, "unclassified": private_unclassified}


def _anchor(source):
    return {key: source.get(key) for key in ("asset_id", "page", "paragraph_id", "bbox")}


def _sanitize_labels(mapping, segments, aliases):
    result = copy.deepcopy(mapping)
    sources = {item["source_id"]: item for item in segments}
    visible = [re.sub(r"\s+", "", sources[aliases[alias]].get("text", ""))
        for alias in aliases if sources[aliases[alias]].get("kind") != "image"
        and result_assignment(result, alias) in {"document", "node"}]
    def keep(value):
        text = re.sub(r"\s+", "", value)
        return value if not text or any(text in source for source in visible) else ""
    result["document_title"] = keep(result["document_title"])
    for node in result["nodes"]:
        node["title"] = keep(node["title"])
        node["label"] = keep(node["label"])
    return result


def result_assignment(mapping, alias):
    if alias in mapping["document_source_ids"]:
        return "document"
    if any(alias in node["source_ids"] for node in mapping["nodes"]):
        return "node"
    return "private"


def _hydrate_block(source, is_math, source_id):
    is_image = source.get("kind") == "image"
    media = source.get("asset_ref") if is_image else None
    if is_image and not media:
        raise DocumentUnconfirmable("图像来源缺少可信资源引用")
    return {"id": f"source:{source_id}", "type": "image" if is_image else "math" if is_math else "text",
        "origin": "source", "text": None if is_image else source.get("text", ""),
        "rows": source.get("rows"), "asset_id": media, "source_ids": [source_id],
        "source_anchor": _anchor(source)}


def _private_source(source, source_id):
    is_image = source.get("kind") == "image"
    result = {"source_id": source_id, "text": "" if is_image else source.get("text", ""),
        "source_anchor": _anchor(source)}
    if is_image:
        result.update(kind="image", asset_id=source.get("asset_ref"))
    return result
