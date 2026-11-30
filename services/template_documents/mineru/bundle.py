"""MinerU input adapter for the existing private source bundle contract."""

import hashlib
from io import BytesIO
import time
from PIL import Image
from services.template_search.storage import MEDIA_DOCX, MEDIA_PDF
from ..source_bundle import finish_bundle
from ..source_conversion import docx_to_pdf
from .runner import VERSION
from .pages import parse_pages


def prepare_source_bundle(prepared_files, template_id, file_store, *, include_reference_layout=True):
    assets, pages, segments, errors, originals, warnings = [], [], [], [], [], []
    rendered = {}
    deadline = time.monotonic() + 300
    for index, item in enumerate(prepared_files, 1):
        data, media = item["bytes"], item["media_type"]
        source = item.get("original_ref") or file_store.save(template_id, item["filename"], data, media)
        if source["sha256"] != hashlib.sha256(data).hexdigest():
            raise ValueError("原件内容与已登记指纹不一致")
        source = {**source, "role": "original"}
        originals.append(source)
        assets.append(source)
        prefix = f"f{index}-{source['sha256'][:10]}"
        word = data if media == MEDIA_DOCX else None
        ref = source
        try:
            if word:
                pdf = docx_to_pdf(word, timeout_seconds=max(0.1, min(90, deadline - time.monotonic())))
                rendered[source["asset_id"]] = pdf
                ref = {
                    **file_store.save(template_id, prefix + "-preview.pdf", pdf),
                    "role": "document_pdf",
                    "source_asset_id": source["asset_id"],
                }
                assets.append(ref)
            elif media == MEDIA_PDF:
                pdf = data
            else:
                with Image.open(BytesIO(data)) as img:
                    if img.width * img.height > 40_000_000:
                        raise ValueError("原件图片尺寸超过安全范围")
                    out = BytesIO()
                    img.convert("RGB").save(out, "PDF", resolution=150)
                    pdf = out.getvalue()
            physical, rows, images = parse_pages(
                pdf, ref, template_id, file_store, deadline, prefix, word=word, original=source
            )
            pages.extend(physical)
            segments.extend(rows)
            assets.extend(images)
        except (ValueError, RuntimeError, OSError) as exc:
            code = str(exc) if str(exc).startswith("MINERU_") else "MINERU_PARSE_FAILED"
            errors.append({"code": code, "file_index": index, "message": code})
    bundle = finish_bundle(
        prepared_files,
        template_id,
        file_store,
        include_reference_layout,
        deadline,
        assets,
        pages,
        segments,
        errors,
        originals,
        rendered,
        warnings,
    )
    bundle["file_parser"] = VERSION
    return bundle
