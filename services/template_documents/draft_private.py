"""Apply teacher source reclassification to the matching private answer version."""
from __future__ import annotations

import copy

from .validation import DocumentUnconfirmable


def migrate_unclassified(document, private, segments):
    result = copy.deepcopy(private or {"answers": [], "unclassified": []})
    sources = {item["source_id"]: item for item in segments}
    handling = {item["source_id"]: item for item in document["source_handling"]}
    if set(handling) != set(sources):
        raise DocumentUnconfirmable("来源账本与已保存原件不一致")
    questions = set()

    def visit(items):
        for item in items:
            questions.add(item["id"])
            visit(item["children"])

    for section in document["sections"]:
        visit(section["questions"])
    _remove_moved_answers(result, handling)
    result["unclassified"] = [_private_source(source_id, sources[source_id])
        for source_id, change in handling.items() if change["disposition"] == "unclassified"]
    answered = {source_id for entry in result["answers"] for source_id in entry.get("source_ids", [])}
    for source_id, change in handling.items():
        disposition = change["disposition"]
        if disposition == "answer" and source_id not in answered:
            target = change.get("node_id")
            if target is not None and target not in questions:
                raise DocumentUnconfirmable("答案来源必须关联有效题目")
            _append_answer(result["answers"], target or f"reference:{source_id}",
                           _source_block(sources[source_id], source_id))
        elif disposition == "excluded" and not change.get("teacher_acknowledged"):
            raise DocumentUnconfirmable("排除来源必须逐项由教师确认")
    return result


def validate_teacher_draft(document, private, segments, source_ids, asset_ids):
    from .source_anchors import validate_source_anchors
    from .validation import validate_coverage

    migrated = migrate_unclassified(document, private, segments)
    validate_coverage(document, migrated, source_ids)
    validate_source_anchors(document, migrated, segments, asset_ids)
    return migrated


def _remove_moved_answers(private, handling):
    for entry in private["answers"]:
        kept = []
        for block in entry.get("blocks", []):
            ids = block.get("source_ids") or entry.get("source_ids", [])
            keep = [source_id for source_id in ids
                if handling.get(source_id, {}).get("disposition") == "answer"]
            if keep and len(keep) != len(ids):
                raise DocumentUnconfirmable("合并来源的答案需要按段重新分类")
            if keep:
                kept.append(block)
        entry["blocks"] = kept
        entry["source_ids"] = [source_id for source_id in entry.get("source_ids", [])
            if handling.get(source_id, {}).get("disposition") == "answer"]
    private["answers"] = [item for item in private["answers"] if item["source_ids"] and item["blocks"]]


def _private_source(source_id, source):
    image = source.get("kind") == "image"
    result = {"source_id": source_id, "text": "" if image else source.get("text", ""),
        "source_anchor": {key: source.get(key) for key in ("asset_id", "page", "paragraph_id", "bbox")}}
    if image:
        result.update(kind="image", asset_id=source.get("asset_ref"))
    return result


def _append_answer(answers, question_id, block):
    entry = next((item for item in answers if item["question_id"] == question_id), None)
    if entry is None:
        entry = {"question_id": question_id, "source_ids": [], "blocks": []}
        answers.append(entry)
    source_id = block["source_ids"][0]
    if any(source_id in item.get("source_ids", []) for item in answers):
        raise DocumentUnconfirmable("原文来源已存在于私有答案")
    entry["source_ids"].append(source_id)
    entry["blocks"].append(block)


def _source_block(source, source_id):
    image = source.get("kind") == "image"
    media = source.get("asset_ref") if image else None
    if image and not media:
        raise DocumentUnconfirmable("图像答案缺少可信资源引用")
    kind = "image" if image else source.get("kind") if source.get("kind") in {"math", "table"} else "text"
    return {"id": f"teacher-source:{source_id}", "type": kind, "origin": "source",
        "text": None if image else source.get("text", ""), "rows": source.get("rows"),
        "asset_id": media, "source_ids": [source_id], "source_anchor": {
            key: source.get(key) for key in ("asset_id", "page", "paragraph_id", "bbox")}}
