"""Conservative geometry and printed-furniture evidence for reference-layout regions.

Only literal source-text patterns and box geometry are used as evidence so results stay
reproducible from a snapshot alone; every helper is pure and raises nothing.
"""
from __future__ import annotations

import re

SUB_LABEL_TEXT = re.compile(r"^\s*[（(](\d{1,2})[）)]")
SUB_LABEL_FIELD = re.compile(r"^[（(](\d{1,2})[）)]$")
_PAGE_NO = re.compile(r"第\s*\d+\s*页")
_TOTAL_PAGES = re.compile(r"共\s*\d+\s*页")
_SCANNER_MARKS = ("扫描全能王", "扫描App")


def normalize_text(value):
    return re.sub(r"\s+", "", str(value or ""))


def is_ocr_element(element):
    return element.get("source_method") == "local_pdf_ocr" or element.get("editable") is False


def page_furniture(element, header_title=None):
    """Reason string when the element is provably printed page furniture, else None."""
    raw, flat = str(element.get("text") or ""), normalize_text(element.get("text"))
    if "密封线" in flat or flat.startswith("机密★") or ("机密" in flat and "考试结束" in flat):
        return "密封/装订保密标记（印刷固定内容）"
    if _PAGE_NO.search(flat) and _TOTAL_PAGES.search(flat):
        return "页码（印刷固定内容）"
    if any(mark in raw for mark in _SCANNER_MARKS):
        return "扫描工具水印（非试卷内容）"
    title = normalize_text(header_title)
    if len(flat) >= 4 and title and flat in title:
        return "页眉/页脚试卷标题重复（印刷固定内容）"
    return None


def sub_label_digits(element):
    """Printed sub-question digits from the extraction candidate or the line text."""
    field = SUB_LABEL_FIELD.match(str(element.get("number_label_candidate") or "").strip())
    if field: return field.group(1)
    text = SUB_LABEL_TEXT.match(str(element.get("text") or ""))
    return text.group(1) if text else None


def _boxes(elements):
    boxes = []
    for element in elements:
        box = element.get("bbox") or {}
        x, y = float(box.get("x") or 0), float(box.get("y") or 0)
        width, height = float(box.get("width") or 0), float(box.get("height") or 0)
        boxes.append((element, x, y, x + width, y + height))
    return boxes


def column_boundary(elements, page_width):
    """Return an x boundary splitting two text columns, or None when unprovable.

    A boundary is accepted only when no box crosses it, both sides hold enough
    elements, and it keeps real clearance inside the middle band of the page.
    """
    boxes = _boxes(elements)
    if len(boxes) < 6 or page_width <= 0: return None
    starts = sorted({round(box[1], 4) for box in boxes})
    best = None
    for a, b in zip(starts, starts[1:]):
        if b - a < page_width * 0.04: continue
        left_ends = [box[3] for box in boxes if box[1] <= a]
        inner = max(left_ends) if left_ends else a
        boundary = (inner + b) / 2 if inner < b else (a + b) / 2
        if not page_width * 0.3 <= boundary <= page_width * 0.7: continue
        left = [box for box in boxes if box[1] < boundary]
        right = [box for box in boxes if box[1] >= boundary]
        if min(len(left), len(right)) < max(3, round(len(boxes) * 0.15)): continue
        clearance = min(boundary - max(box[3] for box in left), min(box[1] for box in right) - boundary)
        if clearance < page_width * 0.02: continue
        if best is None or clearance > best[0]: best = (clearance, boundary)
    return best[1] if best else None


def page_reading_order(elements, page_width):
    """Column-aware reading order: left column top-down first, then right column top-down."""
    boxes = _boxes(elements)
    boundary = column_boundary(elements, page_width)
    indexed = list(enumerate(boxes))
    if boundary is None:
        ordered = sorted(indexed, key=lambda item: (item[1][2], item[0]))
    else:
        left = sorted((item for item in indexed if item[1][1] < boundary), key=lambda item: (item[1][2], item[0]))
        right = sorted((item for item in indexed if item[1][1] >= boundary), key=lambda item: (item[1][2], item[0]))
        ordered = left + right
    return [item[1][0] for item in ordered]


def element_crop(page):
    """The crop frame apply_candidate_review derives page-relative boxes from."""
    source = page.get("source_page") or {}
    box = source.get("bbox_px")
    if isinstance(box, dict) and box.get("width") and box.get("height"):
        return {"x": float(box["x"]), "y": float(box["y"]), "width": float(box["width"]), "height": float(box["height"])}
    if isinstance(box, (list, tuple)) and len(box) == 4:
        return {"x": float(box[0]), "y": float(box[1]), "width": float(box[2]) - float(box[0]),
                "height": float(box[3]) - float(box[1])}
    size = page.get("page_size_pt") or {}
    return {"x": 0.0, "y": 0.0, "width": float(size.get("width") or 0), "height": float(size.get("height") or 0)}


def normalized_bbox(element, crop):
    """Element bbox normalized against the review crop; clamped into the 0..1 frame."""
    if crop["width"] <= 0 or crop["height"] <= 0: raise ValueError("页面缺少尺寸，无法生成逐元素坐标")
    box = element.get("bbox") or {}
    x = min(max((float(box.get("x") or 0) - crop["x"]) / crop["width"], 0.0), 1.0)
    y = min(max((float(box.get("y") or 0) - crop["y"]) / crop["height"], 0.0), 1.0)
    width = min(float(box.get("width") or 0) / crop["width"], 1.0 - x)
    height = min(float(box.get("height") or 0) / crop["height"], 1.0 - y)
    return {"x": x, "y": y, "width": width, "height": height}
