"""Run the local-only extraction step for a reference layout job."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json

from services.template_documents.repository import TemplateDocumentRepository
from services.template_search.storage import TemplateFileStore
from .layout_jobs import LayoutJobRepository


def _combined_hash(assets):
    packed = "\n".join(f"{a['asset_id']}:{a['sha256']}" for a in assets)
    return hashlib.sha256(packed.encode()).hexdigest()


def _preview_pages(pages, source_pages):
    sizes = {row.get("asset_id"): (row.get("width"), row.get("height")) for row in source_pages}
    output, photo_pages = [], {}
    for page in pages:
        source = page.get("source_page") or {}
        asset_id = source.get("asset_id")
        if page.get("physical_page_status") not in {
                "candidate_requires_confirmation", "photo_candidate_requires_confirmation"} or not asset_id:
            output.append({**page, "elements": [dict(e) for e in page.get("elements", [])]})
            continue
        if asset_id not in photo_pages:
            photo_size = source.get("source_photo_size_px")
            width, height = (photo_size if isinstance(photo_size, list) and len(photo_size) == 2
                else sizes.get(asset_id, (None, None)))
            if not width or not height: raise ValueError("原照片像素尺寸缺失，不能生成比例预览")
            row = {"page": len(output) + 1, "page_size_pt": {"width": width, "height": height},
                "source_pixel_size": [width, height], "physical_page_status": "candidate_requires_confirmation",
                "source_page": {"asset_id": asset_id, "page": 1}, "elements": []}
            photo_pages[asset_id] = row; output.append(row)
        target = photo_pages[asset_id]
        crop = source.get("bbox_px") or [0, 0, *target["source_pixel_size"]]
        if isinstance(crop, dict): x0, y0, cw, ch = (crop[k] for k in ("x", "y", "width", "height"))
        else: x0, y0, x1, y1 = crop; cw, ch = x1 - x0, y1 - y0
        for element in page.get("elements", []):
            item = dict(element); normalized = item.get("bbox_normalized"); pixel_box = item.get("bbox_px")
            if isinstance(normalized, dict):
                item["bbox"] = {"x": x0 + normalized["x"] * cw, "y": y0 + normalized["y"] * ch,
                    "width": normalized["width"] * cw, "height": normalized["height"] * ch}
            elif isinstance(pixel_box, dict):
                item["bbox"] = {"x": x0 + pixel_box["x"], "y": y0 + pixel_box["y"],
                    "width": pixel_box["width"], "height": pixel_box["height"]}
            item["page"] = target["page"]; target["elements"].append(item)
    return output


def run_reference_layout_job(job_id, *, repository=None):
    jobs = LayoutJobRepository(repository)
    job = jobs.jobs.get_by_job_id(job_id)
    if not job or job.get("job_kind") != "reference_layout" or job.get("status") != "QUEUED": return
    job = jobs.start(job)
    if not job: return
    try:
        templates = TemplateDocumentRepository(jobs.jobs)
        bundle = templates.get_source_bundle(job["template_id"])
        if not bundle: raise ValueError("原件预处理包不存在")
        from .upload_source_purposes import primary_original_assets
        assets = primary_original_assets(bundle)
        if not assets: raise ValueError("原件列表为空")
        if _combined_hash(assets) != job["source_sha256"]: raise ValueError("原件hash已变化，请重新读取会话")
        files = [{"asset_id": a["asset_id"], "sha256": a["sha256"], "filename": a["filename"]} for a in assets]
        from services.reference_layout.assemble import EXTRACTION_VERSION
        layout = bundle.get("reference_layout")
        if (not isinstance(layout, dict) or layout.get("source_sha256") != job["source_sha256"]
                or layout.get("extractor_version") != EXTRACTION_VERSION):
            from services.reference_layout.assemble import build_reference_layout
            prepared = [{"filename": asset["filename"], "media_type": asset["media_type"],
                "bytes": TemplateFileStore().read(asset["storage_key"]), "original_ref": asset} for asset in assets]
            rendered = {asset["source_asset_id"]: TemplateFileStore().read(asset["storage_key"])
                for asset in bundle.get("assets", []) if asset.get("role") == "document_pdf"}
            layout, _ = build_reference_layout(prepared, assets, TemplateFileStore(), job["template_id"],
                bundle.get("pages", []), 300, rendered_pdfs=rendered, source_assets=bundle.get("assets", []))
        if layout.get("source_sha256") != job["source_sha256"]:
            raise ValueError("原件版式hash与本次提取任务不一致")
        layout = dict(layout)
        record = {"extractor_version": EXTRACTION_VERSION, "template_id": job["template_id"], "source_sha256": job["source_sha256"],
            "layout_hash": layout.get("layout_hash"), "version": int(layout.get("version") or 1),
            "status": "REVIEW_REQUIRED", "job_status": "COMPLETED", "job_id": job_id,
            "layout": {"pages": layout.get("pages", [])}, "issues": layout.get("issues", []),
            "question_bindings": layout.get("question_bindings", []), "header_bindings": [],
            "source_order_candidates": layout.get("source_order_candidates", []),
            "source_files": files, "preview_scale": "source_pixels_unscaled",
            "updated_at": datetime.now(timezone.utc).isoformat()}
        from services.workbench.reference_layout_renderer import LayoutRenderError, render_reference_template
        preview_pages = _preview_pages(record["layout"]["pages"], bundle.get("pages", []))
        record["preview_page_source_ids"] = [(page.get("source_page") or {}).get("asset_id") for page in preview_pages]
        preview_record = dict(record, layout={"pages": preview_pages})
        qrefs = {e.get("question_ref") for p in record["layout"]["pages"] for e in p.get("elements", [])
                 if e.get("role") == "question" and e.get("question_ref")}
        try:
            _, preview_pdf, preview_report = render_reference_template(preview_record,
                {"questions": [{"id": ref, "text": "〔题区待绑定〕"} for ref in sorted(qrefs)], "fields": {}},
                preview=True, preview_mode="source_restore")
            ref = TemplateFileStore().save(job["template_id"], "参考版式预览.pdf", preview_pdf)
            record.update(preview_asset_id=ref["asset_id"], preview_asset_sha256=ref["sha256"], preview_report=preview_report)
        except LayoutRenderError as exc:
            record["preview_report"] = exc.fit_report
        if not jobs.update_session_layout(job["session_id"], job["template_id"], job["source_sha256"], record):
            raise ValueError("工作会话原件来源已变化；旧版式未保存")
        jobs.finish(job, "COMPLETED", layout=record)
    except Exception as exc:
        jobs.update_session_layout(job["session_id"], job["template_id"], job["source_sha256"], {
            "template_id": job["template_id"], "source_sha256": job["source_sha256"],
            "job_id": job_id, "job_status": "FAILED", "status": "FAILED", "error": str(exc)[:300]})
        jobs.finish(job, "FAILED", error=str(exc))
