"""Render editable Word/PDF pages from a confirmed source layout and report fit."""
from io import BytesIO
from docx import Document
from docx.enum.section import WD_SECTION
from docx.shared import Twips
from services.template_documents.source_conversion import docx_to_pdf
from .reference_layout_docx import estimate_height, paragraph, table
from .reference_layout_errors import LayoutRenderError, fail, preview_issue, raise_if_overflow
from .reference_layout_geometry import check_box, content_capacity, content_text, validate_columns
from .reference_layout_pdf_check import finalize_render
from .reference_layout_preview import preview_layout, render_candidate_element
from .reference_layout_element_policy import render_reviewed_element
from .layout_workflow import binding_hash
from .reference_layout_docx_source import reuse_source_package
from .reference_layout_docx_expectations import expected_source_text

def render_reference_template(lock_record, content, *, source_docx=None, preview=False, preview_mode="layout"):
    report = {"status": "UNSUPPORTED", "accepted": False, "page_count": 0,
              "overflow": [], "issues": [], "locked_version": None,
              "layout_hash": None, "source_sha256": None}
    allowed = {"LOCKED"} if not preview else {"LOCKED", "DRAFT", "REVIEW_REQUIRED", "CANDIDATE"}
    if not isinstance(lock_record, dict) or lock_record.get("status") not in allowed:
        fail(report, "LAYOUT_NOT_LOCKED", "版式尚未由教师锁定")
    if preview_mode not in {"layout", "source_restore"} or (preview_mode == "source_restore" and not preview):
        fail(report, "PREVIEW_MODE_INVALID", "原件文字复原只能生成教师预览")
    if (not lock_record.get("version") or not lock_record.get("layout_hash")
            or not lock_record.get("source_sha256")):
        fail(report, "LAYOUT_FINGERPRINT_MISSING", "缺少锁定版号、原件哈希或版式指纹")
    if lock_record["status"] == "LOCKED":
        digest = binding_hash(lock_record.get("question_bindings", []), lock_record.get("header_bindings", []),
                              lock_record.get("material_group_bindings", []))
        if any(lock_record.get(key) != lock_record.get(locked) for key, locked in (
                ("version", "locked_version"), ("layout_hash", "locked_layout_hash"),
                ("source_sha256", "locked_source_sha256"))) or digest != lock_record.get("locked_bindings_hash"):
            fail(report, "LAYOUT_LOCK_MISMATCH", "锁定版号、原件哈希或绑定指纹已变化")
    docx_sources = [item for item in lock_record.get("source_files", [])
                    if str(item.get("filename", "")).lower().endswith(".docx")]
    if not preview and docx_sources and source_docx is None:
        fail(report, "DOCX_SOURCE_REQUIRED", "DOCX参考版式必须从已锁定原件包复用")
    report.update(locked_version=lock_record.get("version"), layout_hash=lock_record.get("layout_hash"),
                  source_sha256=lock_record.get("source_sha256"))
    layout = lock_record.get("layout") or {}
    preview_factor = 1.0
    if preview:
        layout, preview_factor = preview_layout(layout)
        report.update(preview_scale_factor=preview_factor, physical_size_calibrated=False,
                      preview_mode=preview_mode,
                      preview_scope="teacher_private_reference_text" if preview_mode == "source_restore" else "layout_candidate")
    pages = layout.get("pages") or []
    if not pages or not isinstance(content, dict) or not isinstance(content.get("questions"), list):
        fail(report, "LAYOUT_CONTENT_MISSING", "缺少页面版式或题目内容")
    questions = {item["id"]: item for item in content["questions"] if isinstance(item, dict) and item.get("id")}
    fields = content.get("fields") or {}
    question_regions, answer_regions, field_regions = {}, {}, {}
    for page in pages:
        for element in page.get("elements", []):
            role, ref = element.get("role"), element.get("question_ref")
            if role == "question" and ref:
                if ref in question_regions: fail(report, "QUESTION_REGION_DUPLICATE", f"题区重复：{ref}")
                question_regions[ref] = (page, element)
            elif role == "answer_space" and ref:
                answer_regions.setdefault(ref, []).append((page, element))
            elif element.get("content_ref"):
                ref = element["content_ref"]
                if ref in field_regions: fail(report, "HEADER_REGION_DUPLICATE", f"卷头区域重复：{ref}")
                field_regions[ref] = (page, element)
    values = {**fields, **(content.get("materials") or {})}
    require_questions = content.get("require_complete_questions", not preview)
    require_fields = content.get("require_complete_fields", True)
    if ((require_questions and set(questions) != set(question_regions))
            or set(questions) - set(question_regions)
            or (require_fields and set(values) != set(field_regions)) or set(values) - set(field_regions)):
        fail(report, "CONTENT_REGION_MISMATCH", "题目或卷头字段与确认区域未能一一对应")
    if preview and set(question_regions) - set(questions):
        report["issues"].append({"code": "PREVIEW_QUESTION_UNBOUND", "message": "部分题区尚未绑定模板题目"})
    if preview and set(field_regions) - set(fields):
        report["issues"].append({"code": "PREVIEW_HEADER_UNBOUND", "message": "部分卷头字段尚未绑定内容"})
    document = Document()
    expected_text = [[] for _ in pages]
    report["page_geometry"] = []
    for index, page in enumerate(pages):
        size = page.get("page_size_pt") or {}
        width, height = size.get("width"), size.get("height")
        if not width or not height: fail(report, "PAGE_SIZE_MISSING", f"第{page.get('page')}页缺少纸张尺寸")
        column_count = validate_columns(page, report, preview=preview)
        report["page_geometry"].append({"page": page["page"], "width_pt": width,
            "height_pt": height, "column_count": column_count})
        section = document.sections[0] if index == 0 else document.add_section(WD_SECTION.NEW_PAGE)
        section.page_width, section.page_height = Twips(round(width * 20)), Twips(round(height * 20))
        section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Twips(0)
        for element in page.get("elements", []):
            role, kind = element.get("role"), element.get("type")
            box = check_box(element, page, report, preview=preview)
            handled, text = render_reviewed_element(document, element, box, page, report,
                lock_record, preview, preview_mode)
            if handled:
                if text: expected_text[index].append(text)
                continue
            if source_docx and any(str(source_id).startswith(("docx-node-", "docx-header", "docx-footer"))
                                   for source_id in element.get("source_ids", [])):
                continue
            if role == "question":
                if preview and element.get("question_ref") not in questions:
                    paragraph(document, box, "", element.get("style"), "dashed_rect")
                    preview_issue(report, "PREVIEW_QUESTION_UNBOUND", page["page"],
                        f"第{page['page']}页有题区尚未绑定模板题目", element.get("id"))
                continue
            if role == "answer_space":
                if kind not in {"line", "rect", "region"}:
                    fail(report, "ANSWER_SPACE_UNSUPPORTED", f"未支持的答题区元素：{kind}")
                if kind != "region": paragraph(document, box, "", element.get("style"),
                    "dashed" if preview and kind == "line" else kind)
                continue
            if element.get("content_ref"):
                if preview and element.get("content_ref") not in values:
                    placeholder = "〔待绑定卷头/材料〕"
                    paragraph(document, box, placeholder, element.get("style"), "dashed_rect")
                    expected_text[index].append(placeholder)
                    preview_issue(report, "PREVIEW_CONTENT_UNBOUND", page["page"],
                        f"第{page['page']}页有内容区域尚未绑定", element.get("id"))
                continue
            if preview:
                handled, text = render_candidate_element(document, element, box, page, report, preview_mode)
                if handled:
                    if text: expected_text[index].append(text)
                    continue
            if role == "column" or kind == "region": continue
            if role != "fixed": fail(report, "ELEMENT_ROLE_UNSUPPORTED", f"未支持的版式元素角色：{role}")
            if kind in {"text", "line", "rect"}:
                text = element.get("text", "")
                expected_text[index].append(text)
                paragraph(document, box, text, element.get("style"),
                          kind if kind in {"line", "rect"} else None)
            elif kind == "table":
                rows = element.get("rows")
                if rows: expected_text[index].extend(str(text) for row in rows for text in row)
                table(document, box, rows)
            else: fail(report, "ELEMENT_UNSUPPORTED", f"未支持的固定元素类型：{kind}")
        if preview and preview_mode == "source_restore": continue
        for ref, (region_page, element) in question_regions.items():
            if region_page is not page: continue
            if ref not in questions: continue
            box, question = check_box(element, page, report, preview=preview), questions[ref]
            try: text = content_text(question)
            except ValueError as exc: fail(report, "CONTENT_UNSUPPORTED", str(exc))
            expected_text[index].append(text)
            style = element.get("style") or {}
            required = estimate_height(text, box["width"], style.get("font_size_pt", 11),
                                       style.get("line_height_pt"))
            answer = question.get("answer_space_height_pt", 0)
            spans = {}
            for answer_page, answer_element in answer_regions.get(ref, []):
                answer_box = answer_element.get("bbox")
                if not answer_box: continue
                span = spans.setdefault(answer_page["page"], [answer_box["y"], answer_box["y"] + answer_box["height"]])
                span[0], span[1] = min(span[0], answer_box["y"]), max(span[1], answer_box["y"] + answer_box["height"])
            available_answer = max((bottom - top for top, bottom in spans.values()), default=0)
            if not answer and question.get("answer_space_lines"):
                answer = question["answer_space_lines"] * max(
                    [((item[1].get("style") or {}).get("line_height_pt") or 18)
                     for item in answer_regions.get(ref, [])] or [18])
            if required > box["height"]:
                report["overflow"].append({"page": page["page"], "region_id": element.get("id"),
                    "question_id": ref, "required_pt": round(required + answer, 2),
                    "available_pt": box["height"], "delta_pt": round(required - box["height"], 2),
                    "content_capacity": content_capacity(box, style, available_answer)})
                continue
            if answer > available_answer:
                report["overflow"].append({"page": page["page"], "region_id": element.get("id"),
                    "question_id": ref, "required_pt": answer,
                    "available_pt": available_answer, "delta_pt": answer - available_answer,
                    "reason": "答题区高度不足"})
                continue
            if not source_docx: paragraph(document, box, text, style)
        for ref, (region_page, element) in field_regions.items():
            if region_page is not page: continue
            if source_docx and any(str(source_id).startswith(("docx-header", "docx-footer"))
                                   for source_id in element.get("source_ids", [])): continue
            if ref not in values: continue
            box, value = check_box(element, page, report, preview=preview), values[ref]
            value = "、".join(value) if isinstance(value, list) else str(value)
            expected_text[index].append(value)
            style = element.get("style") or {}
            required = estimate_height(value, box["width"], style.get("font_size_pt", 11),
                                       style.get("line_height_pt"))
            if required > box["height"]:
                report["overflow"].append({"page": page["page"], "region_id": element.get("id"),
                    "question_id": ref, "required_pt": round(required, 2),
                    "available_pt": box["height"], "delta_pt": round(required - box["height"], 2)})
                continue
            if not source_docx: paragraph(document, box, value, style)
    raise_if_overflow(report, preview)
    output = BytesIO()
    document.save(output)
    docx = output.getvalue()
    if source_docx is not None and not preview:
        docx = reuse_source_package(source_docx, lock_record, content, report)
        expected_text = expected_source_text(docx, len(pages))
    pdf = docx_to_pdf(docx)
    return finalize_render(docx, pdf, pages, expected_text, report, preview, lock_record)
