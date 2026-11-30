"""Evidence-aware normalization of the existing rule parser output."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from services.exam.template_parser import DocxTextExtractor, RuleTemplateParser
from services.exam.template_parser_images import extract_paragraphs_from_image
from services.exam.template_parser_sections import _collect_sections
from .question_evidence import has_question_content, has_partial_preview_notice
from .score_evidence import document_scores
from .pdf_text import extract_pdf_pages

_COUNT = re.compile(r"(?:共|有)\s*(\d+)\s*(?:道|小)?题")
_TOTAL = re.compile(r"(?:满分|总分)[:：\s]*(\d+(?:\.\d+)?)\s*分")
_DURATION = re.compile(r"(?:考试时间|时间|时量)[:：\s]*(\d+)\s*分钟")
def _paragraphs(files: list[dict[str, Any]], *, deadline_utc: str | None = None) -> tuple[list[str], list[str], dict[str, Any]]:
    names = [item["filename"] for item in files]
    if all(item["media_type"].startswith("image/") for item in files):
        paragraphs, failed, missing = [], [], []
        for index, item in enumerate(files, 1):
            lines = extract_paragraphs_from_image(item["filename"], item["bytes"])
            paragraphs.extend(lines)
            if not lines:
                missing.append(index)
                failed.append(f"第 {index} 张图片没有可识别文字")
        return paragraphs, failed, {"page_count": len(files), "declared_page_count": None,
            "printed_page_numbers": [], "missing_pages": missing,
            "page_text_coverage": len(files) - len(failed), "manual_check_required": True,
            "source_complete": not failed}
    filename, data = names[0], files[0]["bytes"]
    if Path(filename).suffix.lower() == ".pdf":
        extracted = extract_pdf_pages(data, deadline_utc=deadline_utc)
        count, page_lines = extracted["page_count"], extracted["page_texts"]
        lines = [line.strip() for page in page_lines for line in page.splitlines() if line.strip()]
        coverage = sum(bool(page.strip()) for page in page_lines)
        declared_match = re.search(r"(?:共\s*(\d+)\s*页|第\s*\d+\s*页\s*/\s*(\d+)\s*页)", "\n".join(lines[:80]))
        declared = int(next(group for group in declared_match.groups() if group)) if declared_match else None
        missing = extracted["missing_pages"]
        printed = sorted({int(number) for number in re.findall(r"第\s*(\d+)\s*页", "\n".join(lines[:120]))})
        expected = set(range(1, (declared or count or 0) + 1))
        page_label_gaps = sorted(expected - set(printed)) if printed else []
        if declared and count and declared > count:
            missing.extend(range(count + 1, declared + 1))
        extraction_errors = [f"原卷声明 {declared} 页，附件实际 {count} 页"] if declared and declared != count else []
        extraction_errors.extend(f"{item['code']}: {item['message']}" for item in extracted["errors"])
        evidence = {"page_count": count, "declared_page_count": declared, "printed_page_numbers": printed,
            "missing_pages": sorted(set(missing)), "page_text_coverage": coverage,
            "ocr_pages": extracted["ocr_pages"], "ocr_errors": [item["code"] for item in extracted["errors"]],
            "page_count_mismatch": declared is not None and declared != count,
            "page_label_gaps": page_label_gaps,
            "manual_check_required": declared is None or bool(page_label_gaps) or bool(extracted["ocr_pages"]),
            "source_complete": extracted["source_complete"] and not extraction_errors}
        return lines, extraction_errors, evidence
    lines = DocxTextExtractor.extract_paragraphs(data)
    errors = [] if lines else ["DOCX 未识别到文字"]
    return lines, errors, {"page_count": None, "declared_page_count": None, "printed_page_numbers": [],
        "missing_pages": [], "page_text_coverage": 1 if lines else 0,
        "page_count_mismatch": False, "page_label_gaps": [],
        "manual_check_required": True, "source_complete": bool(lines)}


def _extraction_review_items(errors: list[str]) -> list[dict[str, Any]]:
    items = []
    for error in errors:
        prefix, separator, message = error.partition(":")
        code = prefix if separator and prefix.startswith(("OCR_", "PDF_")) else "SOURCE_FILE_INCOMPLETE"
        items.append({"code": code, "message": message.strip() if code != "SOURCE_FILE_INCOMPLETE" else error,
                      "blocking": True})
    return items


def _question_paragraphs(paragraphs: list[str]) -> list[str]:
    result = []
    for index, line in enumerate(paragraphs):
        if RuleTemplateParser.is_answer_boundary(line, index):
            break
        result.append(line)
    return result


def parse_structure(files: list[dict[str, Any]], *, deadline_utc: str | None = None) -> dict[str, Any]:
    paragraphs, extraction_errors, completeness = _paragraphs(files, deadline_utc=deadline_utc)
    exam_text = _question_paragraphs(paragraphs)
    if has_partial_preview_notice(exam_text):
        completeness['source_complete'] = False
        completeness['preview_restricted'] = True
        extraction_errors.append('原件明确注明仅展示部分试题或需解锁完整试卷，不能作为完整模板')
    if not exam_text:
        completeness["question_body_coverage"] = []
        completeness["question_body_complete"] = False
        return {"structure": {"schema_version": 1, "title": "", "title_source": "unknown",
                "duration_minutes": None, "duration_source": "unknown", "total_score_x100": None,
                "total_score_source": "unknown", "sections": [], "answer_visibility": "teacher_only"},
            "review_items": [{"code": "NO_SECTIONS_FOUND", "message": "未识别到试卷结构", "blocking": True},
                *_extraction_review_items(extraction_errors)],
            "parse_warnings": extraction_errors, "complete": False,
            "completeness_evidence": completeness,
            "question_text": ""}
    parsed = RuleTemplateParser.parse(exam_text, files[0]["filename"])
    raw_sections = _collect_sections(exam_text, RuleTemplateParser)
    sections, review, question_coverage, score_coverage, body_coverage = [], [], [], [], []
    for index, (raw, detected) in enumerate(zip(raw_sections, parsed["sections"]), 1):
        sid, header = detected["id"], raw["header_line"]
        question_numbers = [item["num"] for item in raw["questions"]]
        count_match = _COUNT.search(header)
        count = int(count_match.group(1)) if count_match else None
        count_source = "document" if count is not None else None
        sequential_numbers = bool(question_numbers) and question_numbers == list(
            range(question_numbers[0], question_numbers[0] + len(question_numbers)))
        if count is None and sequential_numbers:
            count, count_source = len(question_numbers), "question_numbering"
        item_scores, score_consistent = document_scores(raw, count)
        if count is not None and question_numbers and (len(question_numbers) != count or not sequential_numbers):
            review.append({"code": "QUESTION_COUNT_COVERAGE_CONFLICT", "section_id": sid,
                           "message": f"第 {index} 大题题号覆盖 {len(question_numbers)}/{count}", "blocking": True})
        if not score_consistent:
            review.append({"code": "QUESTION_SCORE_COVERAGE_CONFLICT", "section_id": sid,
                           "message": f"第 {index} 大题逐题分值覆盖不一致", "blocking": True})
        if count is None:
            review.append({"code": "SECTION_COUNT_UNKNOWN", "section_id": sid,
                           "message": f"第 {index} 大题题数待核对", "blocking": True})
        if count is None or len(item_scores) != count or not all(score > 0 for score in item_scores):
            scores = None
            review.append({"code": "SECTION_SCORES_UNKNOWN", "section_id": sid,
                           "message": f"第 {index} 大题逐题分值待核对", "blocking": True})
        else:
            scores = item_scores
        slots = []
        if scores and detected["question_type"] != "material_group":
            slots = [{"slot_id": f"{sid}:slot:{order}", "order": order,
                "question_type": detected["question_type"], "score_x100": score,
                "material_group_id": None} for order, score in enumerate(scores, 1)]
        if detected["question_type"] == "material_group":
            review.append({"code": "MATERIAL_SUBSLOTS_UNKNOWN", "section_id": sid,
                           "message": f"第 {index} 大题的共享材料子题类型待教师确认", "blocking": True})
        question_bodies = sum(has_question_content(item.get("body_lines", [item.get("line", "")]))
                              for item in raw["questions"])
        unnumbered_body = has_question_content(raw.get("body_lines", []))
        if question_numbers:
            body_verified = len(question_numbers) == count and question_bodies == len(question_numbers)
            if question_bodies < len(question_numbers):
                review.append({"code": "QUESTION_BODY_COVERAGE_CONFLICT", "section_id": sid,
                    "message": f"第 {index} 大题有题号但缺少对应题干内容", "blocking": True})
        elif detected["question_type"] == "essay" and count == 1 and unnumbered_body:
            body_verified = True
        else:
            body_verified = False
            code = "QUESTION_BODY_COVERAGE_UNKNOWN" if unnumbered_body else "QUESTION_BODY_MISSING"
            message = f"第 {index} 大题没有可核验的实际题干内容"
            review.append({"code": code, "section_id": sid, "message": message, "blocking": True})
        sections.append({"section_id": sid, "order": index, "title": header,
            "question_type": detected["question_type"], "count": count, "count_source": count_source,
            "item_scores_x100": scores, "scores_source": "document" if scores else None,
            "total_score_x100": sum(scores) if scores else None, "slots": slots, "material_groups": []})
        numbered_coverage = bool(question_numbers) and count is not None and len(question_numbers) == count and sequential_numbers
        essay_coverage = detected["question_type"] == "essay" and count == 1 and body_verified
        coverage_basis = "numbered_questions" if numbered_coverage else "single_essay_body" if essay_coverage else "unverified"
        question_coverage.append({"section_id": sid, "declared_count": count,
            "observed_question_numbers": question_numbers, "coverage_basis": coverage_basis,
            "verified": numbered_coverage or essay_coverage})
        body_coverage.append({"section_id": sid, "observed_numbered_bodies": question_bodies,
            "has_unnumbered_text": unnumbered_body, "verified": body_verified})
        score_coverage.append({"section_id": sid, "required_count": count,
            "recognized_scores": len(item_scores), "verified": scores is not None})
    duration = _DURATION.search("\n".join(exam_text[:15]))
    declared = _TOTAL.search("\n".join(exam_text[:15]))
    section_total = sum(section["total_score_x100"] for section in sections) if sections and all(
        section["total_score_x100"] is not None for section in sections) else None
    declared_x100 = int(round(float(declared.group(1)) * 100)) if declared else None
    if declared_x100 is not None and section_total is not None and declared_x100 != section_total:
        review.append({"code": "TOTAL_SCORE_CONFLICT", "message": "原卷总分与分值合计不一致", "blocking": True})
    if extraction_errors:
        review.extend(_extraction_review_items(extraction_errors))
    title_in_doc = next((line for line in exam_text[:5] if parsed["title"] and parsed["title"] in line), None)
    question_body_complete = all(item["verified"] for item in body_coverage)
    structure = {"schema_version": 1, "title": parsed["title"],
        "title_source": "document" if title_in_doc else "filename",
        "duration_minutes": int(duration.group(1)) if duration else None,
        "duration_source": "document" if duration else "unknown",
        "total_score_x100": section_total if section_total is not None else declared_x100,
        "total_score_source": "section_sum" if section_total is not None else "document" if declared_x100 else "unknown",
        "sections": sections, "answer_visibility": "teacher_only"}
    return {"structure": structure, "review_items": review, "parse_warnings": parsed.get("warnings", []),
            "complete": completeness["source_complete"] and bool(sections) and question_body_complete,
            "completeness_evidence": {**completeness, "question_coverage": question_coverage,
                "score_coverage": score_coverage, "question_body_coverage": body_coverage,
                "question_body_complete": question_body_complete},
            "question_text": "\n".join(exam_text)}
