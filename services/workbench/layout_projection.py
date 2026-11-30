"""Sanitize the teacher-facing reference-layout snapshot."""
import copy
from .layout_error_projection import safe_layout_error


def reference_layout_projection(raw):
    if not isinstance(raw, dict): return None
    allowed = ("template_id", "source_sha256", "status", "job_status", "job_id", "version",
        "layout_hash", "locked_version", "locked_layout_hash", "locked_source_sha256",
        "structure_version", "question_bindings", "header_bindings", "material_group_bindings", "binding_suggestions",
        "issues", "preview_report", "preview_asset_id", "preview_scale", "preview_page_source_ids",
        "candidate_page_setup", "candidate_note", "source_order_candidates",
        "adaptation_attempts", "adaptation", "render_files",
        "fit_report", "error", "invalidated_reason", "updated_at")
    result = {key: copy.deepcopy(raw[key]) for key in allowed if key in raw}
    if result.get("error"): result["error"] = safe_layout_error(result["error"])
    result["candidate_page_setup"] = [{key: row[key] for key in
        ("page", "page_order", "paper", "columns", "physical_page_group", "paper_evidence",
         "physical_width_mm", "physical_height_mm", "status") if key in row}
        for row in raw.get("candidate_page_setup", []) if isinstance(row, dict)]
    result["render_files"] = [{key: asset[key] for key in ("asset_id", "filename", "media_type") if key in asset}
        for asset in raw.get("render_files", []) if isinstance(asset, dict)]
    layout = raw.get("layout")
    if isinstance(layout, dict):
        safe_pages = []
        for page in layout.get("pages", []):
            safe = {key: copy.deepcopy(page[key]) for key in ("page", "page_order", "paper", "columns", "page_size_pt",
                "source_pixel_size", "rotation", "physical_width_mm", "physical_height_mm", "physical_page_status",
                "physical_page_group", "physical_measurement_evidence") if key in page}
            source_page = page.get("source_page")
            if isinstance(source_page, dict):
                safe["source_page"] = {key: copy.deepcopy(source_page[key]) for key in
                    ("asset_id", "page", "bbox_px", "transform", "candidate_preview_asset_id",
                     "candidate_preview_asset_ids", "source_photo_size_px") if key in source_page}
            safe["elements"] = []
            for element in page.get("elements", []):
                projected = {key: copy.deepcopy(element[key]) for key in
                    ("id", "role", "type", "bbox", "bbox_px", "bbox_normalized", "question_ref", "content_ref",
                     "style", "confidence", "handwriting_status", "number_label_candidate") if key in element}
                review = element.get("reviewed")
                if isinstance(review, dict): projected["reviewed"] = {key: review[key] for key in
                    ("layout_version", "at", "disposition", "exclude_reason") if key in review}
                safe["elements"].append(projected)
            safe_pages.append(safe)
        result["layout"] = {"pages": safe_pages}
    return result
