"""Apply explicit per-page and per-region teacher corrections to a layout candidate."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

_PAPER = {"A3_LANDSCAPE": (420, 297), "A3_PORTRAIT": (297, 420),
          "A4_LANDSCAPE": (297, 210), "A4_PORTRAIT": (210, 297)}


def _box_px(value, page):
    if isinstance(value, dict): return value
    if isinstance(value, (list, tuple)) and len(value) == 4:
        x0, y0, x1, y1 = value
        return {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}
    return {"x": 0, "y": 0, "width": page.get("source_pixel_size", [0, 0])[0],
            "height": page.get("source_pixel_size", [0, 0])[1]}


def _physical_size(page, config):
    if config.get("paper_evidence") and config.get("paper") == "CUSTOM_MEASURED":
        width, height = config.get("physical_width_mm"), config.get("physical_height_mm")
        if not width or not height: raise ValueError("自定义纸型需要填写实测宽和高")
        return {"width": width * 72 / 25.4, "height": height * 72 / 25.4}, "teacher_measured"
    if config.get("paper_evidence") and config.get("paper") in _PAPER:
        width, height = _PAPER[config["paper"]]
        return {"width": width * 72 / 25.4, "height": height * 72 / 25.4}, "teacher_measured"
    if page.get("physical_page_status") in {"source_document", "pdf_mediabox", "document_render"}:
        return page.get("page_size_pt"), page["physical_page_status"]
    return None, "candidate_requires_confirmation"


def apply_candidate_review(record, configurations, source_sha256):
    source_pages = record.get("layout", {}).get("pages", [])
    by_page = {page.get("page"): page for page in source_pages}
    configs = {row["page"]: row for row in configurations}
    if set(by_page) != set(configs): raise ValueError("必须逐项核对所有候选页")
    groups = {}
    for number, page in by_page.items():
        config = configs[number]
        source_id = (page.get("source_page") or {}).get("asset_id") or f"page:{number}"
        group = config.get("physical_page_group") or f"page:{number}"
        groups.setdefault((source_id, group), []).append((page, config))
    pages, review_time = [], datetime.now(timezone.utc).isoformat()
    for index, ((source_id, group), members) in enumerate(groups.items(), 1):
        configs_for_page = {row[1].get("paper_evidence") for row in members}
        papers = {row[1].get("paper") for row in members}
        orders = {row[1].get("page_order", row[1]["page"]) for row in members}
        if len(configs_for_page) > 1 or len(papers) > 1 or len(orders) > 1:
            raise ValueError("合并页面的纸型、顺序和测量依据必须一致")
        if next(iter(configs_for_page)) and next(iter(papers)) not in {*_PAPER, "CUSTOM_MEASURED"}:
            raise ValueError("纸张尺寸测量依据必须配合A3/A4纸型")
        if any(row[1].get("physical_width_mm") != members[0][1].get("physical_width_mm")
                or row[1].get("physical_height_mm") != members[0][1].get("physical_height_mm") for row in members):
            raise ValueError("合并页面的实测纸张尺寸必须一致")
        page_boxes = []
        for page, _ in members:
            source_page = page.get("source_page") or {}
            page_boxes.append(_box_px(source_page.get("bbox_px"), page) if source_page.get("bbox_px") else
                {"x": 0, "y": 0, "width": (page.get("page_size_pt") or {}).get("width", 0),
                 "height": (page.get("page_size_pt") or {}).get("height", 0)})
        union = {"x": min(box["x"] for box in page_boxes), "y": min(box["y"] for box in page_boxes),
            "width": max(box["x"] + box["width"] for box in page_boxes) - min(box["x"] for box in page_boxes),
            "height": max(box["y"] + box["height"] for box in page_boxes) - min(box["y"] for box in page_boxes)}
        page_size, physical_status = _physical_size(members[0][0], members[0][1])
        if not (page_size or (union["width"] > 0 and union["height"] > 0)):
            raise ValueError("候选页缺少尺寸信息，无法预览")
        elements, crop_ids = [], []
        for page, config in members:
            crop = _box_px((page.get("source_page") or {}).get("bbox_px"), page)
            preview_id = (page.get("source_page") or {}).get("candidate_preview_asset_id")
            if preview_id: crop_ids.append(preview_id)
            edits = config.get("elements", [])
            source_ids = [item.get("id") for item in page.get("elements", [])]
            edit_ids = [item.get("id") for item in edits]
            if len(edit_ids) != len(set(edit_ids)) or set(edit_ids) != set(source_ids):
                raise ValueError("逐元素修订必须与当前页元素一一对应")
            for original in page.get("elements", []):
                edit = next((item for item in edits if item.get("id") == original.get("id")), None)
                if not edit: raise ValueError("每个页面元素都需要逐项核对")
                role = edit.get("role")
                if role not in {"question", "answer_space", "fixed", "column", "excluded", "unknown"}:
                    raise ValueError("元素分类无效")
                normalized = edit.get("bbox_normalized")
                excluded = role == "excluded"
                if not excluded and (not isinstance(normalized, dict) or any(
                        not 0 <= normalized.get(key, -1) <= 1 for key in ("x", "y", "width", "height")
                        ) or normalized["width"] <= 0 or normalized["height"] <= 0
                        or normalized["x"] + normalized["width"] > 1
                        or normalized["y"] + normalized["height"] > 1):
                    raise ValueError("可见元素需要有效的逐项坐标")
                ref = edit.get("question_ref") or original.get("question_ref")
                if role in {"question", "answer_space"} and not ref: raise ValueError("题区和答题区必须绑定题号")
                handwriting = edit.get("handwriting_status") or "unknown"
                if role == "fixed" and handwriting not in {"print", "not_applicable"}:
                    raise ValueError("固定内容必须逐项确认为印刷内容")
                if role == "excluded" and not edit.get("exclude_reason"):
                    raise ValueError("排除区域必须说明是手写、旧题或无关内容")
                item = {**original, "role": role, "question_ref": ref,
                    "handwriting_status": handwriting,
                    "reviewed": {"source_sha256": source_sha256, "layout_version": record["version"],
                        "at": review_time, "disposition": "exclude" if excluded else "include",
                        "exclude_reason": edit.get("exclude_reason")}}
                if normalized:
                    full = {"x": crop["x"] + normalized["x"] * crop["width"],
                        "y": crop["y"] + normalized["y"] * crop["height"],
                        "width": normalized["width"] * crop["width"],
                        "height": normalized["height"] * crop["height"]}
                    page_norm = {"x": (full["x"] - union["x"]) / union["width"],
                        "y": (full["y"] - union["y"]) / union["height"],
                        "width": full["width"] / union["width"], "height": full["height"] / union["height"]}
                    item["bbox_normalized"] = page_norm
                    if page_size:
                        item["bbox"] = {key: page_norm[key] * page_size["width" if key in {"x", "width"} else "height"]
                            for key in ("x", "y", "width", "height")}
                        item.pop("bbox_px", None)
                    else:
                        item["bbox_px"] = {key: page_norm[key] * union["width" if key in {"x", "width"} else "height"]
                            for key in ("x", "y", "width", "height")}
                        item["bbox"] = None
                elements.append(item)
        source_ref = {"page": members[0][0].get("page")}
        if not source_id.startswith("page:"): source_ref["asset_id"] = source_id
        pages.append({"page": index, "page_order": next(iter(orders)), "page_size_pt": page_size, "source_pixel_size": [union["width"], union["height"]],
            "physical_page_status": physical_status, "physical_page_group": group,
            "paper": members[0][1].get("paper"),
            "physical_width_mm": members[0][1].get("physical_width_mm"),
            "physical_height_mm": members[0][1].get("physical_height_mm"),
            "physical_measurement_evidence": members[0][1].get("paper_evidence"),
            "columns": members[0][1].get("columns"), "source_page": {**source_ref,
                **({"bbox_px": union} if "asset_id" in source_ref else {}),
                **({"candidate_preview_asset_ids": crop_ids} if crop_ids else {})}, "elements": elements})
    orders = [page.get("page_order", page["page"]) for page in pages]
    if len(orders) != len(set(orders)): raise ValueError("最终页面顺序必须唯一")
    pages.sort(key=lambda page: page.get("page_order", page["page"]))
    for index, page in enumerate(pages, 1): page["page"] = index
    return pages


def versioned_candidate(record, pages):
    layout = {"pages": pages}
    version = int(record.get("version") or 0) + 1
    for page in layout["pages"]:
        for element in page.get("elements", []):
            if isinstance(element.get("reviewed"), dict): element["reviewed"]["layout_version"] = version
    digest = hashlib.sha256(json.dumps({"source_sha256": record["source_sha256"],
        "version": version, "layout": layout}, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode()).hexdigest()
    requests = dict(record.get("layout_idempotency") or {})
    requests.pop("lock", None); requests.pop("render", None)
    return {**record, "layout": layout, "version": version, "layout_hash": digest,
        "status": "REVIEW_REQUIRED", "locked": False, "preview_asset_id": None, "preview_report": None,
        "fit_report": None, "render_files": [], "question_bindings": [], "header_bindings": [],
        "material_group_bindings": [], "structure_version": None, "layout_idempotency": requests,
        "source_layout_hash": record.get("source_layout_hash") or record.get("layout_hash")}
