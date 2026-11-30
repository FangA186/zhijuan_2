"""Confirmation gates for source coverage and score consistency."""
from __future__ import annotations

from typing import Any

from .contracts import DocumentError, public_structure, validate_document


class DocumentUnconfirmable(ValueError):
    pass


def _block_source_ids(document: dict[str, Any]) -> set[str]:
    found: set[str] = set()

    def blocks(items):
        for block in items:
            if block.get("type") == "source":
                continue
            text = block.get("text")
            latex = block.get("latex")
            rows = block.get("rows")
            has_content = (bool(text and text.strip()) or bool(latex and latex.strip())
                           or bool(rows and any(any(cell.strip() for cell in row) for row in rows))
                           or bool(block.get("asset_id")))
            if has_content:
                found.update(block.get("source_ids", []))

    def question(item):
        blocks(item["blocks"])
        for option in item["options"]:
            blocks(option["blocks"])
        for child in item["children"]:
            question(child)

    blocks(document["document"]["blocks"])
    for section in document["sections"]:
        blocks(section["blocks"])
        for material in section["materials"]:
            blocks(material["blocks"])
        for item in section["questions"]:
            question(item)
    return found


def _leaf_score(item):
    if item["children"]:
        child_scores = [_leaf_score(child) for child in item["children"]]
        if any(score is None for score in child_scores):
            return None
        subtotal = sum(child_scores)
        if item["score_x100"] is not None and item["score_x100"] != subtotal:
            raise DocumentUnconfirmable("材料题父题分值与子题合计不一致")
        return subtotal
    return item["score_x100"]


def validate_coverage(document, private, source_ids):
    handling = {item["source_id"]: item for item in document["source_handling"]}
    if len(handling) != len(document["source_handling"]) or set(handling) != source_ids:
        raise DocumentUnconfirmable("来源账本缺失或重复")
    public_sources = _block_source_ids(document)
    answer_sources = {source_id for answer in private["answers"] for source_id in answer["source_ids"]
                      if answer.get("blocks") and any(block.get("text") or block.get("latex")
                          or block.get("rows") or block.get("asset_id") for block in answer["blocks"])}
    private_unclassified = {item["source_id"] for item in private["unclassified"]
        if item.get("text", "").strip() or (item.get("kind") == "image" and item.get("asset_id"))}
    private_source_refs = ({source_id for answer in private["answers"] for source_id in answer["source_ids"]}
                           | {item["source_id"] for item in private["unclassified"]})
    if private_source_refs - source_ids:
        raise DocumentUnconfirmable("私有解析结果引用了不存在的原文来源")
    marked_unclassified = {source_id for source_id, item in handling.items()
                           if item["disposition"] == "unclassified"}
    if private_unclassified != marked_unclassified:
        raise DocumentUnconfirmable("未归类原文必须保留为unclassified并等待教师核对")
    for item in handling.values():
        if item["disposition"] == "excluded" and not item["teacher_acknowledged"]:
            raise DocumentUnconfirmable("excluded source requires explicit teacher acknowledgement")
    for source_id, item in handling.items():
        disposition = item["disposition"]
        covered = {"document": source_id in public_sources,
                   "answer": source_id in answer_sources,
                   "unclassified": source_id in private_unclassified,
                   "excluded": bool(item["teacher_acknowledged"])}[disposition]
        if not covered:
            raise DocumentUnconfirmable(f"来源 {source_id} 未保留实际内容或显式处理")
    groups = (public_sources, answer_sources, private_unclassified)
    if any(groups[i] & groups[j] for i in range(len(groups)) for j in range(i + 1, len(groups))):
        raise DocumentUnconfirmable("同一来源段落同时进入公开正文和私有答案")
    excluded = {source_id for source_id, item in handling.items() if item["disposition"] == "excluded"}
    if excluded & (public_sources | answer_sources | private_unclassified):
        raise DocumentUnconfirmable("明确排除的来源内容仍残留在文档或私有答案中")
    return document, private


def split_result(payload: dict[str, Any], source_ids: set[str], asset_ids: set[str], source_segments=None):
    document = payload["document"]
    private = {"answers": payload["answers"], "unclassified": payload["unclassified"]}
    validate_document(document, document["template_id"], source_ids, asset_ids)
    if _contains_teacher_block(payload) or any(
            item["disposition"] == "excluded" or item["teacher_acknowledged"]
            for item in document["source_handling"]):
        raise DocumentUnconfirmable("解析角色不能创建教师内容、排除原文或确认教师检查")
    result = validate_coverage(document, private, source_ids)
    if source_segments is not None:
        from .source_anchors import validate_source_anchors
        from .source_content import validate_source_text
        validate_source_anchors(document, private, source_segments, asset_ids)
        validate_source_text(document, private, source_segments)
    return result


def _contains_teacher_block(value):
    if isinstance(value, dict):
        return value.get("origin") == "teacher" or any(_contains_teacher_block(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_teacher_block(item) for item in value)
    return False


def validate_confirmation(document: dict[str, Any], source: dict[str, Any], target_region: dict[str, Any],
                          frozen_region: dict[str, Any], acknowledge_region_difference: bool,
                          source_completeness_acknowledged: bool, private: dict[str, Any],
                          source_ids: set[str]) -> dict[str, Any]:
    if not document["document"]["title"].strip() or not document["sections"]:
        raise DocumentUnconfirmable("试卷标题或大题结构缺失")
    if target_region != frozen_region:
        raise DocumentUnconfirmable("目标地区与上传时冻结的地区不一致")
    source_region = source.get("source_region")
    if source_region and source_region.get("city_code") != target_region.get("city_code") and not acknowledge_region_difference:
        raise DocumentUnconfirmable("原卷地区与本次地区不同，需明确确认差异")
    if not source.get("complete"):
        raise DocumentUnconfirmable("原件预处理发现缺页或提取失败，教师确认不能覆盖此问题")
    if source.get("manual_check_required") and not source_completeness_acknowledged:
        raise DocumentUnconfirmable("请检查完整原件并确认页数完整")
    pending_sources = [item for item in document["source_handling"] if item["disposition"] == "unclassified"]
    validate_coverage(document, private, source_ids)
    if document["unresolved"] or pending_sources:
        raise DocumentUnconfirmable("仍有原文、题目字段或图像待核对项")
    if any(item["disposition"] == "excluded" and not item["teacher_acknowledged"] for item in document["source_handling"]):
        raise DocumentUnconfirmable("教师明确排除的来源段落仍需逐项确认")
    totals = []
    for section in document["sections"]:
        scores = [_leaf_score(question) for question in section["questions"]]
        if not section["title"].strip() or not scores or any(value is None or value <= 0 for value in scores):
            raise DocumentUnconfirmable(f"{section['title']} 的题数或分值待核对")
        computed = sum(scores)
        if section["score_x100"] is None or section["score_x100"] <= 0:
            raise DocumentUnconfirmable(f"{section['title']} 大题分值待核对")
        if section["score_x100"] != computed:
            raise DocumentUnconfirmable(f"{section['title']} 大题分值与小题合计不一致")
        totals.append(computed)
    total = document["document"]["total_score_x100"]
    if total is None or total != sum(totals):
        raise DocumentUnconfirmable("卷面总分与逐题分值合计不一致")
    return public_structure(document)
