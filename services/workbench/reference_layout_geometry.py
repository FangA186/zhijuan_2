"""Validate reference boxes and supported public question text."""
from .reference_layout_errors import fail, preview_issue


def content_capacity(box, style, answer_space_height):
    size = style.get("font_size_pt", 11)
    line_height = style.get("line_height_pt") or size * 1.2
    return {"region_width_pt": box["width"], "region_height_pt": box["height"],
            "font_size_pt": size, "line_height_pt": line_height,
            "max_line_count_estimate": int(box["height"] / line_height),
            "answer_space_height_pt": answer_space_height}


def content_text(item):
    if isinstance(item.get("text"), str):
        return item["text"]
    blocks = item.get("content", [])
    if not isinstance(blocks, list) or any(
            not isinstance(block, dict) or block.get("type") != "text"
            or not isinstance(block.get("text", ""), str) for block in blocks):
        raise ValueError("题目包含尚未支持的非文本内容块，未静默丢弃")
    return "".join(block.get("text", "") for block in blocks)


def check_box(element, page, report, *, preview=False):
    box = element.get("bbox")
    size = page.get("page_size_pt") or {}
    if (not isinstance(box, dict) or any(not isinstance(box.get(k), (int, float)) for k in
            ("x", "y", "width", "height")) or box["width"] <= 0 or box["height"] <= 0
            or box["x"] < 0 or box["y"] < 0 or box["x"] + box["width"] > size.get("width", 0) + 1
            or box["y"] + box["height"] > size.get("height", 0) + 1):
        fail(report, "ELEMENT_BOX_INVALID", f"第{page.get('page')}页元素{element.get('id')}坐标无效")
    if element.get("confidence", 0) < 0.9:
        message = f"第{page.get('page')}页元素{element.get('id')}未达到锁版置信度"
        if not preview: fail(report, "ELEMENT_UNCERTAIN", message)
        preview_issue(report, "ELEMENT_UNCERTAIN", page.get("page"), message, element.get("id"))
    return box


def validate_columns(page, report, *, preview=False):
    elements = page.get("elements", [])
    columns = [item.get("bbox") for item in elements if item.get("role") == "column" and item.get("bbox")]
    declared = page.get("columns")
    count = len(declared) if isinstance(declared, list) else declared if isinstance(declared, int) else len(columns)
    if count > 1 and len(columns) != count:
        message = f"第{page.get('page')}页缺少{count}栏完整几何区域"
        if not preview: fail(report, "COLUMN_GEOMETRY_MISSING", message)
        preview_issue(report, "COLUMN_GEOMETRY_MISSING", page.get("page"), message)
    for element in elements:
        if element.get("role") != "question" or str(element.get("content_ref", "")).startswith("material_group:"):
            continue
        box = element.get("bbox")
        if columns and box and not any(box["x"] >= col["x"] and box["y"] >= col["y"]
                and box["x"] + box["width"] <= col["x"] + col["width"]
                and box["y"] + box["height"] <= col["y"] + col["height"] for col in columns):
            message = f"第{page.get('page')}页题区{element.get('id')}未完整落入任何栏"
            if not preview: fail(report, "QUESTION_OUTSIDE_COLUMN", message)
            preview_issue(report, "QUESTION_OUTSIDE_COLUMN", page.get("page"), message, element.get("id"))
    return len(columns)
