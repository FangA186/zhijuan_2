"""Replace mapped DOCX content while retaining its package and page setup."""
from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from .reference_layout_errors import fail


def _safe_package(data, report):
    with ZipFile(BytesIO(data)) as package:
        names = package.namelist()
        blocked = [name for name in names if name.startswith("word/media/") or any(token in name.lower()
            for token in ("comments", "footnotes", "endnotes", "embeddings", "vbaproject"))]
        xml = b"".join(package.read(name) for name in names if name == "word/document.xml"
            or name.startswith(("word/header", "word/footer")) and name.endswith(".xml"))
    markers = (b"w:drawing", b"w:object", b"v:shape", b"w:commentRange", b"w:ins", b"w:del")
    if blocked or any(marker in xml for marker in markers):
        fail(report, "DOCX_UNSUPPORTED_OBJECTS", "原Word含图片、批注、脚注/尾注、修订或浮动对象；需先分类处理")


def _all_elements(layout):
    return {source_id: element for page in layout.get("pages", [])
            for element in page.get("elements", []) for source_id in element.get("source_ids", [])}


def _text(node):
    return "".join(item.text or "" for item in node.iter(qn("w:t"))).strip()


def _set_paragraph(node, text):
    paragraph = Paragraph(node, node.getparent())
    properties = node.pPr
    run_properties = next((child.rPr for child in node.findall(qn("w:r")) if child.rPr is not None), None)
    for child in list(node):
        if child is not properties:
            node.remove(child)
    run = paragraph.add_run(text)
    if run_properties is not None:
        run._r.insert(0, run_properties)


def _values(content):
    return {**(content.get("fields") or {}), **(content.get("materials") or {}),
            **{item["id"]: item.get("text", "") for item in content.get("questions", [])}}


def _reviewed(element, lock_record):
    review = element.get("reviewed") or {}
    return (review.get("disposition") == "include"
            and review.get("source_sha256") == lock_record.get("source_sha256")
            and review.get("layout_version") == lock_record.get("version"))


def _update_node(node, element, values, lock_record, report):
    role, ref = element.get("role"), element.get("question_ref") or element.get("content_ref")
    if role == "excluded":
        review = element.get("reviewed") or {}
        if (review.get("disposition") != "exclude" or not review.get("exclude_reason")
                or review.get("source_sha256") != lock_record.get("source_sha256")
                or review.get("layout_version") != lock_record.get("version")):
            fail(report, "DOCX_EXCLUSION_UNREVIEWED", f"原Word排除项未复核：{element.get('id')}")
        return False
    if role not in {"fixed", "question", "answer_space"} or not _reviewed(element, lock_record):
        fail(report, "DOCX_BODY_UNMAPPED", f"原Word内容未按当前锁定版复核：{element.get('id')}")
    if role == "fixed" and not element.get("content_ref"):
        expected = element.get("fixed_text")
        if expected is None or expected != _text(node):
            fail(report, "DOCX_FIXED_TEXT_MISMATCH", f"原Word固定文字未确认或已变化：{element.get('id')}")
    if role == "question" or element.get("content_ref"):
        if not ref or ref not in values:
            fail(report, "DOCX_CONTENT_BINDING_MISSING", f"原Word内容区缺少绑定：{element.get('id')}")
        if node.tag != qn("w:p"):
            fail(report, "DOCX_TABLE_REPLACEMENT_UNSUPPORTED", f"暂不支持替换表格题区：{element.get('id')}")
        _set_paragraph(node, str(values[ref]))
    elif role == "answer_space":
        if node.tag != qn("w:p"):
            fail(report, "DOCX_TABLE_ANSWER_UNSUPPORTED", f"暂不支持表格答题区：{element.get('id')}")
        _set_paragraph(node, "")
    return True


def _body_nodes(document):
    return [node for node in document.element.body if node.tag in {qn("w:p"), qn("w:tbl")}]


def _replace_headers(document, layout, values, lock_record, report):
    elements = _all_elements(layout)
    seen = set()
    for section in document.sections:
        parts = (section.header, section.footer, section.first_page_header, section.first_page_footer,
                 section.even_page_header, section.even_page_footer)
        for part in parts:
            partname = part.part.partname
            if partname in seen: continue
            seen.add(partname)
            stem = Path(partname).stem
            if any(any(cell.text.strip() for row in table.rows for cell in row.cells) for table in part.tables):
                fail(report, "DOCX_HEADER_TABLE_UNSUPPORTED", f"原Word页眉/页脚含表格：{stem}")
            for number, paragraph in enumerate(part.paragraphs, 1):
                source_id = f"docx-{stem}-p{number}"
                if not _text(paragraph._p):
                    continue
                element = elements.get(source_id)
                if not element:
                    fail(report, "DOCX_HEADER_UNMAPPED", f"原Word页眉/页脚未分类：{source_id}")
                if not _update_node(paragraph._p, element, values, lock_record, report):
                    paragraph._p.getparent().remove(paragraph._p)


def reuse_source_package(source_docx, lock_record, content, report):
    """Use the source DOCX as base, changing only explicitly bound source nodes."""
    if not isinstance(source_docx, bytes) or not source_docx:
        fail(report, "DOCX_SOURCE_MISSING", "缺少原Word文件字节")
    digest = hashlib.sha256(source_docx).hexdigest()
    sources = [item for item in lock_record.get("source_files", [])
        if str(item.get("filename", "")).lower().endswith(".docx")]
    if len(sources) != 1 or sources[0].get("sha256") != digest:
        fail(report, "DOCX_SOURCE_HASH_MISMATCH", "原Word文件与锁定版来源文件哈希不一致")
    _safe_package(source_docx, report)
    document = Document(BytesIO(source_docx))
    layout, values = lock_record.get("layout") or {}, _values(content)
    elements = _all_elements(layout)
    id_map = {f"docx-node-{number}": node for number, node in enumerate(document.element.iter(), 1)}
    for source_id, node in id_map.items():
        if node not in _body_nodes(document) or not _text(node):
            continue
        element = elements.get(source_id)
        if not element:
            fail(report, "DOCX_BODY_UNMAPPED", f"原Word正文未出现在锁定版：{source_id}")
        keep = _update_node(node, element, values, lock_record, report)
        if not keep:
            node.getparent().remove(node)
    _replace_headers(document, layout, values, lock_record, report)
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def resolve_trusted_source_docx(lock_record, source_bundle=None, file_store=None, template_id=None):
    """Read the sole DOCX original named by the locked source manifest."""
    from services.template_search.storage import TemplateFileStore
    from .upload_source_purposes import structure_file_refs
    files = [item for item in structure_file_refs(lock_record)
             if str(item.get("filename", "")).lower().endswith(".docx")]
    if not files:
        return None
    if len(files) != 1 or not files[0].get("asset_id") or not files[0].get("sha256"):
        raise ValueError("锁定版DOCX来源不唯一或缺少文件哈希")
    if source_bundle is None:
        from services.template_documents.repository import TemplateDocumentRepository
        source_bundle = TemplateDocumentRepository().get_source_bundle(
            template_id or lock_record.get("template_id"))
    asset = next((item for item in (source_bundle or {}).get("assets", [])
        if item.get("role") == "original" and item.get("asset_id") == files[0]["asset_id"]
        and item.get("sha256") == files[0]["sha256"]), None)
    if not asset or not asset.get("storage_key"):
        raise ValueError("锁定版DOCX原件无法从可信文件存储中定位")
    data = (file_store or TemplateFileStore()).read(asset["storage_key"])
    if hashlib.sha256(data).hexdigest() != files[0]["sha256"]:
        raise ValueError("可信文件存储中的DOCX原件哈希不匹配")
    return data


def resolve_or_report_source_docx(lock_record, template_id):
    from .reference_layout_errors import LayoutRenderError
    try:
        return resolve_trusted_source_docx(lock_record, template_id=template_id)
    except ValueError as exc:
        raise LayoutRenderError({"status": "UNSUPPORTED", "accepted": False, "page_count": 0,
            "overflow": [], "issues": [{"code": "DOCX_SOURCE_UNAVAILABLE", "message": str(exc)}]}) from exc


def resolve_source_docx_for_render(lock_record):
    from .reference_layout_errors import fail
    report = {"status": "UNSUPPORTED", "accepted": False, "page_count": 0,
        "overflow": [], "issues": [], "locked_version": lock_record.get("version"),
        "layout_hash": lock_record.get("layout_hash"), "source_sha256": lock_record.get("source_sha256")}
    try:
        return resolve_trusted_source_docx(lock_record)
    except (ValueError, OSError):
        fail(report, "DOCX_SOURCE_UNSUPPORTED", "锁定的DOCX原件缺失、不唯一或哈希无法验证；未生成文件")
