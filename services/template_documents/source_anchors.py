"""Bind AI source anchors to the physical segments they claim."""
from .validation import DocumentUnconfirmable


def validate_source_anchors(document, private, source_segments, asset_ids):
    sources = {item["source_id"]: item for item in source_segments}
    for source in source_segments:
        if source.get("kind") == "image" and source.get("asset_ref") not in asset_ids:
            raise DocumentUnconfirmable("原件内嵌图像资源不存在")

    def check(block):
        source_ids = block.get("source_ids", [])
        if block.get("origin") != "source":
            return
        anchor = block.get("source_anchor")
        if not source_ids or not anchor:
            raise DocumentUnconfirmable("原文块缺少可验证来源锚点")
        if not any(_matches(anchor, sources.get(source_id)) for source_id in source_ids):
            raise DocumentUnconfirmable("原文块锚点与所引用原文不一致")

    def blocks(items):
        for block in items:
            check(block)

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
    for answer in private["answers"]:
        blocks(answer["blocks"])
    for item in private["unclassified"]:
        source = sources.get(item["source_id"])
        if not _matches(item["source_anchor"], source):
            raise DocumentUnconfirmable("未归类原文锚点与来源不一致")
        if source.get("kind") == "image" and (item.get("kind") != "image"
                or item.get("asset_id") != source.get("asset_ref")
                or item.get("asset_id") not in asset_ids):
            raise DocumentUnconfirmable("未归类图像未保留其可信原件资源")
        if source.get("kind") != "image" and item.get("kind") == "image":
            raise DocumentUnconfirmable("文本来源不能伪装成图像来源")


def _matches(anchor, source):
    return bool(source and anchor and anchor.get("asset_id") == source.get("asset_id")
        and anchor.get("page") == source.get("page")
        and anchor.get("paragraph_id") == source.get("paragraph_id"))
