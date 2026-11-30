"""Layout extraction that reports uncertainty instead of inventing defaults."""
from __future__ import annotations

import io
import zipfile
import xml.etree.ElementTree as ET

from PIL import Image, ImageOps
from pypdf import PdfReader
from .pdf_bbox import add_pdf_elements, extract_pdf_bbox

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _issue(code, detail):
    return {"code": code, "detail": detail}


def _docx(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        document = ET.fromstring(archive.read("word/document.xml"))
        settings = ET.fromstring(archive.read("word/styles.xml")) if "word/styles.xml" in archive.namelist() else None
        auxiliary = [(name, ET.fromstring(archive.read(name))) for name in archive.namelist()
                     if name.startswith(("word/header", "word/footer")) and name.endswith(".xml")]
    sections = []
    for section in document.iter(WORD + "sectPr"):
        size, margins = section.find(WORD + "pgSz"), section.find(WORD + "pgMar")
        cols = section.find(WORD + "cols")
        if size is None or margins is None:
            sections.append({"page_size_pt": None, "orientation": None, "margins_pt": None,
                             "columns": None})
            continue
        width, height = int(size.get(WORD + "w", 0)) / 20, int(size.get(WORD + "h", 0)) / 20
        sections.append({"page_size_pt": {"width": width, "height": height},
            "orientation": size.get(WORD + "orient") or ("landscape" if width > height else "portrait"),
            "margins_pt": {key: int(margins.get(WORD + key, 0)) / 20
                           for key in ("top", "right", "bottom", "left")},
            "columns": int(cols.get(WORD + "num", 1)) if cols is not None else 1,
            "column_spacing_pt": int(cols.get(WORD + "space", 0)) / 20 if cols is not None else None})
    style_sizes = []
    if settings is not None:
        for node in settings.iter(WORD + "sz"):
            try:
                style_sizes.append(int(node.get(WORD + "val")) / 2)
            except (TypeError, ValueError):
                pass
    blocks = []
    for order, node in enumerate(document.iter(), 1):
        if node.tag == WORD + "p":
            text = "".join(item.text or "" for item in node.iter(WORD + "t"))
            if text.strip():
                style = node.find(f"{WORD}pPr/{WORD}pStyle")
                blocks.append({"order": order, "type": "text", "source_id": f"docx-node-{order}",
                               "text": text, "box": None, "editable": True,
                               "style": {"paragraph_style_id": style.get(WORD + "val")} if style is not None else {}})
        elif node.tag == WORD + "tbl":
            rows = [["".join(t.text or "" for t in cell.iter(WORD + "t"))
                     for cell in row.findall(WORD + "tc")] for row in node.findall(WORD + "tr")]
            blocks.append({"order": order, "type": "table", "source_id": f"docx-node-{order}",
                           "rows": rows, "box": None, "editable": True})
    for name, root in auxiliary:
        role = "header" if "/header" in name else "footer"
        for paragraph_number, paragraph in enumerate(root.iter(WORD + "p"), 1):
            text = "".join(item.text or "" for item in paragraph.iter(WORD + "t")).strip()
            if text:
                blocks.append({"order": len(blocks)+1, "type": "text",
                    "source_id": f"docx-{name.split('/')[-1].removesuffix('.xml')}-p{paragraph_number}", "role": role,
                    "text": text, "box": None, "editable": True, "fixed_text": None,
                    "content_ref": "title" if role == "header" and any(
                        token in text for token in ("试卷", "考试", "年级")) else None})
    issues = []
    if len(sections) > 1:
        issues.append(_issue("MULTIPLE_SECTIONS", "各节版式不同；分页位置仍需按原件核对。"))
    issues.append(_issue("FONT_SIZE_UNCERTAIN", "样式表字号不等同于实际正文使用字号；未推断正文大小。"))
    issues.append(_issue("DOCX_PAGINATION_UNVERIFIED", "DOCX页面分页受Word兼容渲染影响，需用原件预览核对。"))
    if not sections:
        issues.append(_issue("DOCX_PAGE_SETUP_MISSING", "未找到页面设置，不能推断纸张、页边距或分栏。"))
    issues.append(_issue("DOCX_NON_TEXT_ELEMENTS", "浮动图形、横线、答题区和批注未转成可编辑定位块。"))
    return {"source_type": "docx", "pages": [], "sections": sections, "blocks": blocks,
            "document_style": {"declared_style_font_sizes_pt": sorted(set(style_sizes))},
            "reliability": {"status": "review_required", "issues": issues}}


def _pdf(data):
    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted or not reader.pages:
        raise ValueError("PDF加密或不含页面，无法提取版式")
    pages, issues, blocks = [], [], []
    for number, page in enumerate(reader.pages, 1):
        box = page.mediabox
        width, height = float(box.width), float(box.height)
        rotation = int(page.get("/Rotate", 0)) % 360
        pages.append({"page": number, "page_size_pt": {"width": width, "height": height},
                      "rotation": rotation, "physical_page_status": "pdf_mediabox",
                      "columns": None, "regions": [], "elements": []})
        def capture(text, cm, tm, font, size):
            if not text.strip():
                return
            blocks.append({"page": number, "order": len(blocks) + 1, "type": "text",
                "source_id": f"pdf-page-{number}-text-{len(blocks) + 1}", "text": text,
                "box": None, "editable": False})
        page.extract_text(visitor_text=capture)
        if rotation:
            issues.append(_issue("PDF_ROTATION", f"第{number}页有{rotation}度旋转；区域坐标需人工确认。"))
        if not (page.extract_text() or "").strip():
            issues.append(_issue("PDF_PAGE_NO_TEXT", f"第{number}页没有可提取文本；可能是扫描页。"))
        else:
            issues.append(_issue("PDF_REGIONS_UNLOCATED", f"第{number}页仅有文本层；当前未可靠定位题目区域或分栏。"))
    bbox_pages, bbox_issue = extract_pdf_bbox(data)
    if bbox_pages and len(bbox_pages) == len(pages):
        add_pdf_elements({"pages": pages}, bbox_pages)
        for number, source_page in enumerate(bbox_pages, 1):
            lines = source_page["lines"]
            if lines:
                x0 = min(row["bbox"][0] for row in lines)
                y0 = min(row["bbox"][1] for row in lines)
                x1 = max(row["bbox"][2] for row in lines)
                y1 = max(row["bbox"][3] for row in lines)
                pages[number-1]["regions"].append({"role": "content", "bbox": {
                    "x": x0, "y": y0, "width": x1-x0, "height": y1-y0}, "confidence": 0.85})
        issues = [item for item in issues if item["code"] != "PDF_REGIONS_UNLOCATED"]
    elif bbox_issue:
        issues.append(bbox_issue)
    return {"source_type": "pdf", "pages": pages, "sections": [], "blocks": blocks, "document_style": {},
            "reliability": {"status": "review_required", "issues": issues}}


def _image(data, source_bundle):
    with Image.open(io.BytesIO(data)) as opened:
        image = ImageOps.exif_transpose(opened)
        width, height = image.size
        orientation_applied = image.size != opened.size or opened.getexif().get(274) in range(2, 9)
    pages = []
    if source_bundle:
        for row in source_bundle.get("pages", []):
            pages.append({"page": row.get("page"), "page_size_pt": None,
                          "source_pixel_size": {"width": row.get("width"), "height": row.get("height")},
                          "rotation": None, "columns": None, "regions": []})
    issue = _issue("IMAGE_GEOMETRY_UNVERIFIED", "像素尺寸无法确定纸张尺寸、透视或照片内多页边界；版式需人工定位。")
    if not pages:
        pages = [{"page": None, "page_size_pt": None,
                  "source_pixel_size": {"width": width, "height": height}, "rotation": None,
                  "columns": None, "regions": []}]
    return {"source_type": "image", "pages": pages, "sections": [], "blocks": [], "document_style": {},
            "reliability": {"status": "review_required", "issues": [issue],
                            "exif_orientation_applied": orientation_applied}}


def extract_reference_layout(filename, media_type, data, source_bundle=None, rendered_pdf=None):
    """Return observed layout facts and explicit gaps for DOCX, PDF, or image input."""
    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if media_type == DOCX or suffix == "docx":
        result = _docx(data)
        if rendered_pdf:
            reader = PdfReader(io.BytesIO(rendered_pdf), strict=True)
            result["pages"] = [{"page": index, "page_size_pt": {
                "width": float(page.mediabox.width), "height": float(page.mediabox.height)},
                "rotation": int(page.get("/Rotate", 0)) % 360,
                "physical_page_status": "document_render", "columns": None,
                "regions": [], "elements": []} for index, page in enumerate(reader.pages, 1)]
            bbox_pages, bbox_issue = extract_pdf_bbox(rendered_pdf)
            unlocated_blocks = 0
            if bbox_pages and len(bbox_pages) == len(result["pages"]):
                add_pdf_elements({"pages": result["pages"]}, bbox_pages)
                lines = {index: [line for line in page["lines"]] for index, page in enumerate(bbox_pages, 1)}
                for block in result["blocks"]:
                    text = "".join(block.get("text", "").split())
                    matches = [(index, row) for index, rows in lines.items() for row in rows
                               if text and text in "".join(row["text"].split())]
                    if len(matches) == 1:
                        page_number, row = matches[0]
                        block["page"] = page_number
                        block["bbox"] = {"x": row["bbox"][0], "y": row["bbox"][1],
                            "width": row["bbox"][2]-row["bbox"][0],
                            "height": row["bbox"][3]-row["bbox"][1]}
                        result["pages"][page_number-1]["elements"].append({
                            "id": block["source_id"], "source_id": block["source_id"],
                            "page": page_number, "role": block.get("role", "unknown"), "type": block["type"],
                            "text": block.get("text"), "bbox": block["bbox"], "confidence": 0.9,
                            "handwriting_status": "not_applicable", "source_ids": [block["source_id"]],
                            "question_ref": None, "fixed_text": block.get("fixed_text"),
                            "content_ref": block.get("content_ref"), "style": block.get("style", {})})
                    else:
                        unlocated_blocks += 1
            elif bbox_issue:
                result["reliability"]["issues"].append(bbox_issue)
            if unlocated_blocks:
                result["reliability"]["issues"].append(_issue(
                    "DOCX_BLOCK_UNLOCATED",
                    f"{unlocated_blocks} 个DOCX正文块无法唯一锚定到渲染页文字框；"
                    "这些块在复原预览中按原文流式补充，位置需对照原件核对。"))
    elif media_type == "application/pdf" or suffix == "pdf":
        result = _pdf(data)
    elif media_type.startswith("image/") or suffix in {"png", "jpg", "jpeg", "webp"}:
        result = _image(data, source_bundle)
    else:
        raise ValueError("版式提取仅支持DOCX、PDF和常见图片")
    return {"schema_version": 1, **result}
