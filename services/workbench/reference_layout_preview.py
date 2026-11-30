"""Prepare temporary preview geometry from page pixel coordinates."""
from copy import deepcopy

from .reference_layout_docx import estimate_width, paragraph
from .reference_layout_errors import preview_issue


def preview_layout(layout, max_page_pt=1500):
    value = deepcopy(layout)
    scale_applied = 1.0
    for page in value.get("pages", []):
        page["_preview_from_pixels"] = not bool(page.get("page_size_pt"))
        size = page.get("page_size_pt") or page.get("source_pixel_size")
        if isinstance(size, list) and len(size) == 2:
            size = {"width": size[0], "height": size[1]}
        if not isinstance(size, dict) or not size.get("width") or not size.get("height"):
            continue
        page["page_size_pt"] = {"width": float(size["width"]), "height": float(size["height"])}
        for element in page.get("elements", []):
            if element.get("bbox"): continue
            box, dims = element.get("bbox_px"), page.get("source_pixel_size")
            if isinstance(box, dict):
                element["bbox"] = {key: float(box[key]) for key in ("x", "y", "width", "height")}
                continue
            box = element.get("bbox_normalized") or element.get("bbox_normalized_bottom_left")
            if isinstance(box, dict):
                bottom_left = "bbox_normalized_bottom_left" in element
                element["bbox"] = {"x": float(box["x"]) * page["page_size_pt"]["width"],
                    "y": (1 - float(box["y"]) - float(box["height"])) * page["page_size_pt"]["height"]
                    if bottom_left else float(box["y"]) * page["page_size_pt"]["height"],
                    "width": float(box["width"]) * page["page_size_pt"]["width"],
                    "height": float(box["height"]) * page["page_size_pt"]["height"]}
    for page in value.get("pages", []):
        size = page.get("page_size_pt") or {}
        factor = min(1.0, max_page_pt / max(size.get("width", 0), size.get("height", 0), 1))
        scale_applied = min(scale_applied, factor)
        from_pixels = page.pop("_preview_from_pixels", False)
        if factor < 1:
            page["page_size_pt"] = {key: value * factor for key, value in size.items()}
            for element in page.get("elements", []):
                if element.get("bbox"):
                    element["bbox"] = {key: value * factor for key, value in element["bbox"].items()}
                if from_pixels:
                    style = element.get("style") or {}
                    element["style"] = {key: value * factor if key in {"font_size_pt", "line_height_pt"}
                                         else value for key, value in style.items()}
    return value, scale_applied


def render_candidate_element(document, element, box, page, report, mode):
    role = element.get("role")
    if role == "unknown":
        if mode == "source_restore" and element.get("text") and element.get("handwriting_status") in {"printed", "not_applicable"}:
            style = dict(element.get("style") or {})
            if not style.get("font_size_pt"):
                style["font_size_pt"] = element.get("font_size_candidate_pt") or 9
                preview_issue(report, "PREVIEW_FONT_SIZE_ESTIMATED", page["page"],
                    "原文字号未可靠识别，预览使用候选字号", element.get("id"))
            text = element["text"]
            paragraph(document, box, text, style)
            preview_issue(report, "PREVIEW_SOURCE_TEXT", page["page"],
                "含教师私有参考文字，仅用于对照；不可作为学生卷", element.get("id"))
            return True, text
        paragraph(document, box, "", element.get("style"), "dashed_rect")
        preview_issue(report, "PREVIEW_ELEMENT_UNCLASSIFIED", page["page"],
            "页面含未分类元素；未使用OCR文字", element.get("id"))
        return True, ""
    if (role == "fixed" and element.get("text")
            and element.get("handwriting_status") not in {"print", "printed", "not_applicable"}):
        paragraph(document, box, "", element.get("style"), "dashed_rect")
        preview_issue(report, "PREVIEW_HANDWRITING_UNCERTAIN", page["page"],
            "页面含印刷/手写未确认内容", element.get("id"))
        return True, ""
    return False, ""


def render_source_restore_element(document, element, box, page, report):
    if element.get("role") == "answer_space" and element.get("type") == "line":
        paragraph(document, box, "", element.get("style"), "dashed")
        return ""
    if element.get("text"):
        style = dict(element.get("style") or {})
        if element.get("font_size_px"):
            fit = box["width"] / max(estimate_width(element["text"], 1.0), 1e-6)
            style["font_size_pt"] = min(box["height"] * 0.72, round(fit * 0.92, 2))
            if style["font_size_pt"] < box["height"] * 0.72:
                preview_issue(report, "PREVIEW_FONT_SIZE_SHRUNK", page["page"],
                    "按行框宽度上限缩小字号，保证行尾文字完整显示", element.get("id"))
            preview_issue(report, "PREVIEW_FONT_SIZE_DERIVED", page["page"],
                "字号按OCR字形框高映射到约0.72em，保持源图相对行距", element.get("id"))
        elif not style.get("font_size_pt"):
            style["font_size_pt"] = element.get("font_size_candidate_pt") or 9
        style["line_height_pt"] = box["height"]
        paragraph(document, box, element["text"], style)
        preview_issue(report, "PREVIEW_SOURCE_TEXT", page["page"],
            "含OCR识别复原文字，可能包含原答案或批注；仅供教师对照，不可作为学生卷", element.get("id"))
        return element["text"]
    paragraph(document, box, "", element.get("style"), "dashed_rect")
    preview_issue(report, "PREVIEW_SOURCE_UNCLASSIFIED", page["page"],
        "该区域未识别出可显示文字；仅显示位置", element.get("id"))
    return ""
