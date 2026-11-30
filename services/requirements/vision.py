"""Bind supplementary image inputs to their private original or page preview."""
from __future__ import annotations

import base64

from services.api.settings import settings
from services.template_documents.repository import TemplateDocumentRepository
from services.template_search.storage import TemplateFileStore

IMAGE_MEDIA = ("image/png", "image/jpeg")
DOCX_MEDIA = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_IMAGES = settings.vision_max_images
MAX_BYTES = settings.vision_max_bytes


def _row(asset):
    return {"asset_id": asset.get("asset_id"), "sha256": asset.get("sha256"),
            "media_type": asset.get("media_type"), "storage_key": asset.get("storage_key")}


def manifest(session, *, batch_pdf=False):
    """Identity of every vision input; hashed into the frozen requirements input."""
    from services.workbench.source_reference_groups import reference_group
    from .extract import docx_has_pictures
    store = TemplateFileStore()
    bundles, rows = {}, []
    for file in session.get("files") or []:
        if file.get("kind") != "original" or file.get("source_purpose") != "supplementary":
            continue
        template_id = file.get("template_id")
        if template_id not in bundles:
            bundles[template_id] = TemplateDocumentRepository().get_source_bundle(template_id) or {}
        try:
            group = reference_group(bundles[template_id], file["id"])
        except ValueError as exc:
            raise ValueError("补充材料尚未完整保存，请重新上传") from exc
        if not group.get("complete") or group.get("errors"):
            raise ValueError("补充材料尚未完整保存，请重新上传")
        original = next((asset for asset in group.get("assets", [])
                         if asset.get("asset_id") == file["id"] and asset.get("role") == "original"), None)
        if original is None:
            raise ValueError("补充材料尚未完整保存，请重新上传")
        media = original.get("media_type") or file.get("media_type")
        from .mineru_sources import is_mineru_group, figure_previews
        if media in IMAGE_MEDIA:
            rows.append(_row(original))
        elif media == "application/pdf" and file["id"] not in (session["state"].get("material_text_overrides") or {}):
            from .pdf_material import checked_bytes, visual_pages
            data = checked_bytes(store, original)
            for preview, origin in visual_pages(group, original, data, file["name"]):
                rows.append({**_row(preview), "pdf_origin": origin})
        elif media == "application/pdf":
            continue  # The teacher supplied a complete text replacement.
        elif is_mineru_group(bundles[template_id],group):
            rows.extend(_row(asset) for asset in figure_previews(group))
        elif media == DOCX_MEDIA and docx_has_pictures(store.read(original["storage_key"])):
            rows.extend(_row(asset) for asset in group.get("assets", []) if asset.get("role") == "page_preview")
    if sum(not batch_pdf or "pdf_origin" not in row for row in rows) > MAX_IMAGES:
        raise ValueError(f"补充图片与文档页合计最多 {MAX_IMAGES} 张，请分批补充")
    return rows


def payloads(rows, *, store=None):
    store = store or TemplateFileStore()
    result, total = [], 0
    for row in rows or []:
        data = store.read(row["storage_key"])
        total += len(data)
        if total > MAX_BYTES:
            raise ValueError("补充图片合计超过 6MB，请压缩后重新上传")
        result.append({"paragraph_id": row["asset_id"], "relationship_id": row["asset_id"],
                       "sha256": row["sha256"], "media_type": row["media_type"],
                       "data_base64": base64.b64encode(data).decode("ascii")})
    return tuple(result)
