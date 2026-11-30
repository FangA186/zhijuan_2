"""Check that parser output preserves the extracted text for every source ID."""
import re

from .validation import DocumentUnconfirmable


def validate_source_text(document, private, source_segments):
    public, answers, assets = {}, {}, {}

    def blocks(items, target):
        for block in items:
            text = "".join([block.get("text") or "", block.get("latex") or ""] +
                           [cell for row in block.get("rows") or [] for cell in row])
            for source_id in block.get("source_ids", []):
                target[source_id] = target.get(source_id, "") + text
                if block.get("asset_id"):
                    assets.setdefault(source_id, set()).add(block["asset_id"])

    def question(item):
        blocks(item["blocks"], public)
        for option in item["options"]:
            blocks(option["blocks"], public)
        for child in item["children"]:
            question(child)

    blocks(document["document"]["blocks"], public)
    for section in document["sections"]:
        blocks(section["blocks"], public)
        for material in section["materials"]:
            blocks(material["blocks"], public)
        for item in section["questions"]:
            question(item)
    for answer in private["answers"]:
        for block in answer["blocks"]:
            text = "".join([block.get("text") or "", block.get("latex") or ""] +
                           [cell for row in block.get("rows") or [] for cell in row])
            for source_id in block.get("source_ids", []) or answer["source_ids"]:
                answers[source_id] = answers.get(source_id, "") + text
                if block.get("asset_id"):
                    assets.setdefault(source_id, set()).add(block["asset_id"])
    unclassified = {item["source_id"]: item.get("text", "") for item in private["unclassified"]}
    handling = {item["source_id"]: item["disposition"] for item in document["source_handling"]}
    for segment in source_segments:
        source_id = segment["source_id"]
        if segment.get("kind") == "image":
            if (handling[source_id] in {"document", "answer"} and segment.get("asset_ref")
                    and segment["asset_ref"] not in assets.get(source_id, set())):
                raise DocumentUnconfirmable(f"来源 {source_id} 的原件图像未保留")
            continue
        retained = {"unclassified": unclassified.get(source_id, ""),
            "answer": answers.get(source_id, "")}.get(handling[source_id], public.get(source_id, ""))
        original = re.sub(r"\s+", "", segment.get("text", ""))
        if original and original not in re.sub(r"\s+", "", retained):
            raise DocumentUnconfirmable(f"来源 {source_id} 的原文未完整保留")
        if (handling[source_id] in {"document", "answer"} and segment.get("asset_ref")
                and segment["asset_ref"] not in assets.get(source_id, set())):
            raise DocumentUnconfirmable(f"来源 {source_id} 的原件图像未保留")
