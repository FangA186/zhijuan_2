"""Bind per-file layout evidence to immutable uploaded source assets."""
from __future__ import annotations

import hashlib
import json
import re
import time
from .extract import extract_reference_layout
from .image_vision import extract_image_candidates

EXTRACTION_VERSION = "reference-layout-ocr-v5"


def _combine_hash(files):
    content = "\n".join(f"{row['asset_id']}:{row['sha256']}" for row in files).encode()
    return hashlib.sha256(content).hexdigest()


def _image_layout(item, source, store, template_id, page_offset, timeout):
    parsed = extract_image_candidates(item["bytes"], source["asset_id"], timeout)
    output, new_assets, issues = [], [], list(parsed["issues"])
    for offset, candidate in enumerate(parsed["pages"], 1):
        page = page_offset + offset
        image = candidate["image"]
        import io
        encoded = io.BytesIO()
        image.save(encoded, format="PNG")
        asset = store.save(template_id, f"reference-page-candidate-{page}.png", encoded.getvalue())
        new_assets.append({**asset, "role": "layout_candidate_preview", "source_asset_id": source["asset_id"]})
        source_bbox = candidate["source_bbox_px"]
        elements = []
        for number, element in enumerate(candidate["elements"], 1):
            box_px = element.get("bbox_px")
            box_normalized = None
            if box_px:
                box_px = box_px if isinstance(box_px, dict) else dict(zip(
                    ("x", "y", "width", "height"), box_px))
                box_normalized = {key: box_px[key]/(image.width if key in {"x", "width"}
                    else image.height) for key in ("x", "y", "width", "height")}
            elements.append({"id": element.get("id", f"image-{page}-line-{number}"),
                **{key: value for key, value in element.items() if key not in {"id", "bbox_px"}},
                "page": page, "bbox": None, "bbox_px": box_px, "bbox_normalized": box_normalized,
                "source_ids": [source["asset_id"]], "question_ref": element.get("question_ref"),
                "fixed_text": None, "style": {"font_size_px": element.get("font_size_px"),
                    "font_size_pt": None}, "transform": candidate["transform"]})
        output.append({"page": page, "page_size_pt": None,
            "paper_size_candidates": candidate.get("paper_size_candidates", []),
            "source_pixel_size": list(image.size),
            "source_photo_size_px": parsed["source_photo_size_px"],
            "rotation": parsed["rotation"], "columns": None,
            "orientation_selection": parsed["orientation_selection"],
            "orientation_scores": parsed["orientation_scores"],
            "source_page": {"asset_id": source["asset_id"], "page": 1,
                "bbox_px": dict(zip(("x", "y", "width", "height"),
                                    (source_bbox[0], source_bbox[1], source_bbox[2]-source_bbox[0],
                                     source_bbox[3]-source_bbox[1]))),
                "source_photo_size_px": parsed["source_photo_size_px"],
                "transform": candidate["transform"],
                "candidate_preview_asset_id": asset["asset_id"]},
            "elements": elements, "candidate_confidence": candidate["confidence"],
            "column_candidates": [], "region_candidates": parsed["pages"][0]["region_candidates"],
            "page_boundary_candidates": parsed["page_boundary_candidates"],
            "physical_page_status": "photo_candidate_requires_confirmation"})
        for column in parsed["column_candidates"]:
            box = column["bbox_px"]
            region = image.crop((box["x"], box["y"], box["x"]+box["width"], box["y"]+box["height"]))
            encoded_region = io.BytesIO()
            region.save(encoded_region, format="PNG")
            preview = store.save(template_id, f"reference-column-candidate-{page}-{len(output[0]['column_candidates'])+1}.png",
                                 encoded_region.getvalue())
            new_assets.append({**preview, "role": "layout_column_candidate_preview",
                               "source_asset_id": source["asset_id"]})
            output[-1]["column_candidates"].append({**column,
                "candidate_preview_asset_id": preview["asset_id"]})
        for region in parsed["page_boundary_candidates"]:
            if region.get("image") is None:
                output[-1]["page_boundary_candidates"].append({k:v for k,v in region.items() if k!="image"})
                continue
            encoded_region = io.BytesIO()
            region["image"].save(encoded_region, format="PNG")
            preview = store.save(template_id, f"reference-page-boundary-{page}-{len(output[-1]['page_boundary_candidates'])+1}.png",
                                 encoded_region.getvalue())
            new_assets.append({**preview, "role": "layout_page_boundary_preview",
                               "source_asset_id": source["asset_id"]})
            output[-1]["page_boundary_candidates"].append({k:v for k,v in region.items() if k!="image"}
                | {"candidate_preview_asset_id": preview["asset_id"]})
    return output, new_assets, issues, parsed["rotation"]


def build_reference_layout(prepared_files, original_assets, file_store, template_id, source_pages,
                           remaining_seconds=300, rendered_pdfs=None, source_assets=None):
    deadline = time.monotonic() + remaining_seconds
    rendered_pdfs = rendered_pdfs or {}
    source_assets = source_assets or original_assets
    files, pages, assets, issues, offset = [], [], [], [], 0
    for item, original in zip(prepared_files, original_assets):
        source = {key: original[key] for key in ("asset_id", "sha256", "filename") if key in original}
        files.append(source)
        if item["media_type"].startswith("image/"):
            try:
                rows, new_assets, problems, rotation = _image_layout(
                    item, source, file_store, template_id, offset,
                    max(1, min(120, deadline-time.monotonic())))
                pages.extend(rows)
                assets.extend(new_assets)
                issues.extend({**problem, "source_asset_id": source["asset_id"],
                               "rotation_degrees": rotation} for problem in problems)
                offset += len(rows)
            except (ValueError, RuntimeError, TimeoutError, OSError) as exc:
                issues.append({"code": "IMAGE_LAYOUT_EXTRACTION_FAILED", "detail": type(exc).__name__,
                               "source_asset_id": source["asset_id"]})
        else:
            page_asset_ids = {asset["asset_id"] for asset in source_assets
                if asset.get("asset_id") == source["asset_id"]
                or asset.get("source_asset_id") == source["asset_id"]}
            bundle = {"pages": [page for page in source_pages if page.get("asset_id") in page_asset_ids]}
            try:
                extracted = extract_reference_layout(item["filename"], item["media_type"],
                    item["bytes"], bundle, rendered_pdfs.get(source["asset_id"]))
                pages.extend(extracted.get("pages", []))
                issues.extend(extracted["reliability"]["issues"])
            except (ValueError, RuntimeError, OSError) as exc:
                issues.append({"code": "LAYOUT_EXTRACTION_FAILED", "detail": type(exc).__name__,
                               "source_asset_id": source["asset_id"]})
    canonical = {"extractor_version": EXTRACTION_VERSION, "schema_version": 1, "version": 1, "status": "REVIEW_REQUIRED",
        "source_files": files, "source_sha256": _combine_hash(files), "pages": pages,
        "question_bindings": [], "issues": issues}
    order_hints = []
    for upload_index, source in enumerate(files, 1):
        labels = []
        for page in pages:
            if page.get("source_page", {}).get("asset_id") != source["asset_id"]:
                continue
            labels.extend(match.group(1) for element in page["elements"]
                if (match := re.search(r"(?:^|:)q(\d{1,2})(?:\.\d+)?$",
                                       element.get("question_ref") or "")))
        values = [int(label) for label in labels if label]
        order_hints.append({"asset_id": source["asset_id"], "upload_index": upload_index,
            "first_question_number_candidate": min(values) if values else None,
            "confidence": 0.55 if values else 0.0})
    ordered = sorted(order_hints,
        key=lambda row: (row["first_question_number_candidate"] is None,
                         row["first_question_number_candidate"] or row["upload_index"]))
    canonical["source_order_candidates"] = [{**row, "proposed_order": index}
        for index, row in enumerate(ordered, 1)]
    canonical["layout_hash"] = hashlib.sha256(json.dumps(canonical, ensure_ascii=False,
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return canonical, assets
