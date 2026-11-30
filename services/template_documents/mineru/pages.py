"""Physical page previews and MinerU text/table/figure projection."""

from io import BytesIO
import re
import time
from pypdf import PdfReader
from services.template_search.preview import render_pdf_page
from ..source_review import visual_source
from .blocks import extract_blocks
from .runner import read_document
from .word import bind_word_sources, image_only_word


def compact(text):
    return re.sub(r"\s+", "", text)


def parse_pages(pdf, source_ref, template_id, store, deadline, prefix, *, word=None, original=None):
    reader = PdfReader(BytesIO(pdf), strict=True)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 100:
        raise ValueError("PDF加密或页数不在1至100页范围内")
    pages, segments, assets = [], [], []
    # Native Office extraction preserves editable text (including text boxes).
    # Image-only Word documents need the OCR pipeline on their rendered pages.
    native_word = word is not None and not image_only_word(word)
    text_layers = []
    for number, page in enumerate(reader.pages, 1):
        preview = render_pdf_page(pdf, number, timeout_seconds=max(0.1, min(15, deadline - time.monotonic())))
        image = {**store.save(template_id, f"{prefix}-page-{number}.png", preview), "role": "page_preview"}
        assets.append(image)
        pages.append(
            {
                "asset_id": source_ref["asset_id"],
                "page": number,
                "preview_asset_id": image["asset_id"],
                "width": float(page.mediabox.width),
                "height": float(page.mediabox.height),
                "source_ids": [],
            }
        )
        if native_word:
            text_layers.append(compact(page.extract_text() or ""))
    with read_document(word if native_word else pdf, ".docx" if native_word else ".pdf", deadline) as (
        result,
        export,
    ):
        extracted = result["pages"]
        if not native_word and [p["page_idx"] for p in extracted] != list(range(len(pages))):
            raise ValueError("MINERU_OUTPUT_INCOMPLETE")
        for index, pg in enumerate(extracted, 1):
            rows, figures = extract_blocks(
                pg,
                export,
                original if native_word else source_ref,
                None if native_word else index,
                f"{prefix}-m{index}",
                store,
                template_id,
            )
            if native_word:
                for row in rows:
                    value = compact(row["text"])
                    hits = [n for n, text in enumerate(text_layers, 1) if value and value in text]
                    row["page"] = hits[0] if len(hits) == 1 else None
                    row["bbox"] = None
            assets.extend(figures)
            segments.extend(rows)
    if not any(s["kind"] == "text" for s in segments):
        raise ValueError("MINERU_BLOCK_UNREADABLE")
    if word:
        bind_word_sources(word, segments, assets, store, template_id, original, prefix)
    for page in pages:
        visual = visual_source(page["asset_id"], page["page"], page["preview_asset_id"], prefix)
        segments.append(visual)
        page["source_ids"] = [s["source_id"] for s in segments if s["page"] == page["page"]]
    return pages, segments, assets
